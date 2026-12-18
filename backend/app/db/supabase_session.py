"""Supabase PostgREST-backed async session adapter for SQLAlchemy models."""

from __future__ import annotations

import asyncio
import enum
import json
import threading
import uuid
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Type

import httpx

from sqlalchemy import DateTime, Enum as SAEnum, JSON, Uuid, inspect
from sqlalchemy.orm import RelationshipProperty
from sqlalchemy.orm.attributes import set_committed_value
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import (
    BinaryExpression,
    BooleanClauseList,
    ClauseElement,
    Grouping,
    UnaryExpression,
)
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.sql.selectable import Exists, ScalarSelect, Select
from supabase import Client

from app.models.models import Base, Meeting, MeetingSummary, Transcript


def _build_model_registry() -> Tuple[Dict[str, Type[Any]], Dict[Any, Type[Any]]]:
    by_table: Dict[str, Type[Any]] = {}
    by_mapper: Dict[Any, Type[Any]] = {}
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        by_table[mapper.local_table.name] = cls
        by_mapper[mapper] = cls
    return by_table, by_mapper


_TABLE_TO_MODEL, _MAPPER_TO_MODEL = _build_model_registry()


def _serialize_value(val: Any) -> Any:
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, enum.Enum):
        return val.value
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return val


def _parse_datetime(val: Any) -> Optional[datetime]:
    if val is None or isinstance(val, datetime):
        return val
    if isinstance(val, str):
        cleaned = val.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    return val


def _deserialize_column(col: Any, val: Any) -> Any:
    if val is None:
        return None
    col_type = col.type
    if isinstance(col_type, Uuid):
        return val if isinstance(val, uuid.UUID) else uuid.UUID(str(val))
    if isinstance(col_type, DateTime):
        return _parse_datetime(val)
    if isinstance(col_type, SAEnum) and col_type.enum_class is not None:
        if isinstance(val, col_type.enum_class):
            return val
        return col_type.enum_class(val)
    if isinstance(col_type, JSON) and isinstance(val, str):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val
    return val


def _normalize_compare_value(val: Any) -> Any:
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, enum.Enum):
        return val.value
    if isinstance(val, datetime):
        return val.replace(tzinfo=None) if val.tzinfo else val
    return val


def _hydrate_instance(model_cls: Type[Any], row: Dict[str, Any]) -> Any:
    mapper = inspect(model_cls)
    obj = model_cls()
    for prop in mapper.column_attrs:
        col = prop.columns[0]
        if col.name in row:
            val = _deserialize_column(col, row[col.name])
            set_committed_value(obj, prop.key, val)
    return obj


def _snapshot_instance(obj: Any) -> Dict[str, Any]:
    mapper = inspect(type(obj))
    snap: Dict[str, Any] = {}
    for prop in mapper.column_attrs:
        snap[prop.key] = getattr(obj, prop.key, None)
    return snap


def _unwrap_grouping(expr: Any) -> Any:
    while isinstance(expr, Grouping):
        expr = expr.element
    return expr


def _extract_column_ref(expr: Any) -> Optional[Tuple[str, str]]:
    expr = _unwrap_grouping(expr)
    if hasattr(expr, "table") and hasattr(expr, "name") and expr.table is not None:
        return (expr.table.name, expr.name)
    return None


def _extract_literal(expr: Any) -> Tuple[bool, Any]:
    expr = _unwrap_grouping(expr)
    if hasattr(expr, "value"):
        return True, expr.value
    if isinstance(expr, (str, int, float, bool, uuid.UUID, datetime, date, enum.Enum, list, tuple, set)):
        return True, expr
    return False, None


class SupabaseScalarResult:
    def __init__(self, values: List[Any]):
        self._values = list(values)

    def all(self) -> List[Any]:
        return list(self._values)

    def first(self) -> Any:
        return self._values[0] if self._values else None

    def one_or_none(self) -> Any:
        return self._values[0] if self._values else None

    def one(self) -> Any:
        if len(self._values) != 1:
            raise ValueError(f"Expected 1 row, got {len(self._values)}")
        return self._values[0]


class SupabaseResult:
    def __init__(self, rows: List[Any], is_tuple_rows: bool = False):
        self._rows = list(rows)
        self._is_tuple_rows = is_tuple_rows

    def scalars(self) -> SupabaseScalarResult:
        if self._is_tuple_rows:
            return SupabaseScalarResult([r[0] for r in self._rows])
        return SupabaseScalarResult(self._rows)

    def scalar(self) -> Any:
        return self.scalars().first()

    def scalar_one_or_none(self) -> Any:
        return self.scalars().one_or_none()

    def scalar_one(self) -> Any:
        return self.scalars().one()

    def all(self) -> List[Any]:
        return list(self._rows)

    def first(self) -> Any:
        return self._rows[0] if self._rows else None

    def one_or_none(self) -> Any:
        return self._rows[0] if self._rows else None


class SupabaseAsyncSession:
    """AsyncSession-compatible adapter that persists and queries via Supabase PostgREST."""

    _client_lock = threading.Lock()

    def __init__(self, client: Client):
        self._client = client
        self._new: List[Any] = []
        self._deleted: List[Any] = []
        self._tracked: Dict[int, Tuple[Any, Dict[str, Any]]] = {}

    async def _run(self, fn):
        def _locked():
            with self._client_lock:
                return fn()

        for attempt in range(2):
            try:
                return await asyncio.to_thread(_locked)
            except (httpx.RemoteProtocolError, httpx.ReadError, httpx.ConnectError):
                if attempt == 1:
                    raise
                await asyncio.sleep(0.1)

    def _track(self, obj: Any) -> None:
        if obj is not None:
            self._tracked[id(obj)] = (obj, _snapshot_instance(obj))

    def add(self, instance: Any) -> None:
        if instance not in self._new:
            self._new.append(instance)

    def add_all(self, instances: Iterable[Any]) -> None:
        for inst in instances:
            self.add(inst)

    async def delete(self, instance: Any) -> None:
        if instance in self._new:
            self._new.remove(instance)
        elif instance not in self._deleted:
            self._deleted.append(instance)

    async def get(self, model_cls: Type[Any], ident: Any) -> Optional[Any]:
        if ident is None:
            return None
        table = inspect(model_cls).local_table.name
        key_str = _serialize_value(ident)

        def _fetch():
            return self._client.table(table).select("*").eq("id", key_str).limit(1).execute()

        resp = await self._run(_fetch)
        if not resp.data:
            return None
        obj = _hydrate_instance(model_cls, resp.data[0])
        self._track(obj)
        return obj

    async def refresh(self, instance: Any) -> None:
        model_cls = type(instance)
        mapper = inspect(model_cls)
        table = mapper.local_table.name
        ident = getattr(instance, "id", None)
        if ident is None:
            return

        def _fetch():
            return self._client.table(table).select("*").eq("id", _serialize_value(ident)).limit(1).execute()

        resp = await self._run(_fetch)
        if resp.data:
            row = resp.data[0]
            for prop in mapper.column_attrs:
                col = prop.columns[0]
                if col.name in row:
                    set_committed_value(instance, prop.key, _deserialize_column(col, row[col.name]))
            self._track(instance)
        if isinstance(instance, Meeting):
            await self._populate_meeting_defaults([instance])

    async def flush(self) -> None:
        # 1. Insert new objects
        pending_new = list(self._new)
        self._new.clear()
        for obj in pending_new:
            model_cls = type(obj)
            mapper = inspect(model_cls)
            table = mapper.local_table.name
            now = datetime.utcnow()
            payload: Dict[str, Any] = {}
            for prop in mapper.column_attrs:
                col = prop.columns[0]
                val = getattr(obj, prop.key, None)
                if val is None and col.default is not None:
                    arg = col.default.arg
                    val = arg(None) if callable(arg) else arg
                    set_committed_value(obj, prop.key, val)
                if val is None and col.name in ("created_at", "updated_at") and not col.nullable:
                    val = now
                    set_committed_value(obj, prop.key, val)
                if val is not None:
                    payload[col.name] = _serialize_value(val)

            def _insert(tbl=table, data=payload):
                return self._client.table(tbl).insert(data).execute()

            resp = await self._run(_insert)
            if resp.data:
                row = resp.data[0]
                for prop in mapper.column_attrs:
                    col = prop.columns[0]
                    if col.name in row:
                        set_committed_value(obj, prop.key, _deserialize_column(col, row[col.name]))
            self._track(obj)

        # 2. Update modified tracked objects
        for obj, snap in list(self._tracked.values()):
            if obj in self._deleted:
                continue
            model_cls = type(obj)
            mapper = inspect(model_cls)
            table = mapper.local_table.name
            changes: Dict[str, Any] = {}
            for prop in mapper.column_attrs:
                col = prop.columns[0]
                cur = getattr(obj, prop.key, None)
                if cur != snap.get(prop.key):
                    changes[col.name] = _serialize_value(cur)
            if changes:
                if "updated_at" in mapper.columns and "updated_at" not in changes:
                    now = datetime.utcnow()
                    set_committed_value(obj, "updated_at", now)
                    changes["updated_at"] = _serialize_value(now)
                ident = getattr(obj, "id", None)
                if ident is not None:
                    def _update(tbl=table, data=changes, obj_id=_serialize_value(ident)):
                        return self._client.table(tbl).update(data).eq("id", obj_id).execute()

                    await self._run(_update)
                self._track(obj)

        # 3. Delete removed objects
        pending_del = list(self._deleted)
        self._deleted.clear()
        for obj in pending_del:
            table = inspect(type(obj)).local_table.name
            ident = getattr(obj, "id", None)
            if ident is not None:
                def _delete(tbl=table, obj_id=_serialize_value(ident)):
                    return self._client.table(tbl).delete().eq("id", obj_id).execute()

                await self._run(_delete)
            self._tracked.pop(id(obj), None)

    async def commit(self) -> None:
        await self.flush()

    async def rollback(self) -> None:
        self._new.clear()
        self._deleted.clear()

    async def close(self) -> None:
        pass

    async def _fetch_table_rows(
        self,
        table: str,
        push_filters: Optional[List[Tuple[str, str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        def _query():
            q = self._client.table(table).select("*")
            for op_name, col, val in push_filters or []:
                if op_name == "eq":
                    if val is None:
                        q = q.is_(col, "null")
                    else:
                        q = q.eq(col, val)
                elif op_name == "neq":
                    if val is None:
                        q = q.not_.is_(col, "null")
                    else:
                        q = q.neq(col, val)
                elif op_name == "in":
                    q = q.in_(col, val)
                elif op_name == "gte":
                    q = q.gte(col, val)
                elif op_name == "lte":
                    q = q.lte(col, val)
                elif op_name == "gt":
                    q = q.gt(col, val)
                elif op_name == "lt":
                    q = q.lt(col, val)
            return q.execute()

        resp = await self._run(_query)
        return resp.data or []

    def _collect_push_filters(self, primary_table: str, criteria: Sequence[Any]) -> List[Tuple[str, str, Any]]:
        filters: List[Tuple[str, str, Any]] = []
        op_map = {
            operators.eq: "eq",
            operators.ne: "neq",
            operators.ge: "gte",
            operators.le: "lte",
            operators.gt: "gt",
            operators.lt: "lt",
        }
        for crit in criteria:
            crit = _unwrap_grouping(crit)
            if isinstance(crit, BooleanClauseList) and crit.operator == operators.and_:
                filters.extend(self._collect_push_filters(primary_table, crit.clauses))
            elif isinstance(crit, BinaryExpression):
                col_ref = _extract_column_ref(crit.left)
                if not col_ref or col_ref[0] != primary_table:
                    continue
                if crit.operator in op_map:
                    ok, lit = _extract_literal(crit.right)
                    if ok:
                        filters.append((op_map[crit.operator], col_ref[1], _serialize_value(lit)))
                elif crit.operator == operators.in_op:
                    ok, lit = _extract_literal(crit.right)
                    if ok and isinstance(lit, (list, tuple, set)):
                        filters.append(("in", col_ref[1], [_serialize_value(v) for v in lit]))
        return filters

    async def _prepare_context(
        self,
        primary_table: str,
        stmt: Select,
    ) -> Dict[str, Any]:
        """Resolve joins, Exists (.has), and ScalarSelect (.in_(select(...))) into lookup sets."""
        subquery_sets: Dict[int, Set[Any]] = {}
        exists_sets: Dict[int, Tuple[str, Set[Any]]] = {}
        joined_row_filters: List[Tuple[str, Set[Any]]] = []

        async def _scan_expr(expr: Any) -> None:
            expr = _unwrap_grouping(expr)
            if isinstance(expr, BooleanClauseList):
                for c in expr.clauses:
                    await _scan_expr(c)
            elif isinstance(expr, BinaryExpression):
                rhs = _unwrap_grouping(expr.right)
                if expr.operator == operators.in_op and isinstance(rhs, ScalarSelect):
                    inner_res = await self.execute(rhs.element)
                    subquery_sets[id(expr)] = {_normalize_compare_value(v) for v in inner_res.scalars().all()}
            elif isinstance(expr, Exists):
                inner_stmt = expr.element
                inner_table = inner_stmt.froms[0].name if inner_stmt.froms else None
                if inner_table and inner_table in _TABLE_TO_MODEL:
                    inner_cls = _TABLE_TO_MODEL[inner_table]
                    outer_col_name: Optional[str] = None
                    inner_col_name: Optional[str] = None
                    static_criteria: List[Any] = []

                    def _split_corr(c: Any) -> None:
                        nonlocal outer_col_name, inner_col_name
                        c = _unwrap_grouping(c)
                        if isinstance(c, BooleanClauseList) and c.operator == operators.and_:
                            for sub in c.clauses:
                                _split_corr(sub)
                        elif isinstance(c, BinaryExpression) and c.operator == operators.eq:
                            lref = _extract_column_ref(c.left)
                            rref = _extract_column_ref(c.right)
                            if lref and rref:
                                if lref[0] == primary_table and rref[0] == inner_table:
                                    outer_col_name, inner_col_name = lref[1], rref[1]
                                    return
                                if rref[0] == primary_table and lref[0] == inner_table:
                                    outer_col_name, inner_col_name = rref[1], lref[1]
                                    return
                        static_criteria.append(c)

                    for wc in inner_stmt._where_criteria:
                        _split_corr(wc)

                    if outer_col_name and inner_col_name:
                        push = self._collect_push_filters(inner_table, static_criteria)
                        rows = await self._fetch_table_rows(inner_table, push)
                        matched_ids = set()
                        for r in rows:
                            if all(self._eval_sync(sc, r, inner_table, {}, {}, inner_cls) for sc in static_criteria):
                                matched_ids.add(_normalize_compare_value(r.get(inner_col_name)))
                        exists_sets[id(expr)] = (outer_col_name, matched_ids)

        for crit in stmt._where_criteria:
            await _scan_expr(crit)

        # Handle .join(RelAttr) where WHERE references columns of the joined table
        for join_target, onclause, _, _ in stmt._setup_joins:
            if hasattr(join_target, "property") and isinstance(join_target.property, RelationshipProperty):
                rel_prop: RelationshipProperty = join_target.property
                joined_cls = rel_prop.mapper.class_
                joined_table = inspect(joined_cls).local_table.name
                # Find local/remote column pair
                local_col = list(rel_prop.local_columns)[0]
                remote_col = list(rel_prop.remote_side)[0]
                if local_col.table.name != primary_table:
                    local_col, remote_col = remote_col, local_col

                joined_criteria = self._extract_table_criteria(stmt._where_criteria, joined_table)
                if joined_criteria:
                    push = self._collect_push_filters(joined_table, joined_criteria)
                    j_rows = await self._fetch_table_rows(joined_table, push)
                    matching_keys = set()
                    for jr in j_rows:
                        if all(self._eval_sync(jc, jr, joined_table, subquery_sets, exists_sets, joined_cls) for jc in joined_criteria):
                            matching_keys.add(_normalize_compare_value(jr.get(remote_col.name)))
                    joined_row_filters.append((local_col.name, matching_keys))

        return {
            "subquery_sets": subquery_sets,
            "exists_sets": exists_sets,
            "joined_row_filters": joined_row_filters,
        }

    def _extract_table_criteria(self, criteria: Sequence[Any], target_table: str) -> List[Any]:
        found: List[Any] = []
        for c in criteria:
            c = _unwrap_grouping(c)
            if isinstance(c, BooleanClauseList) and c.operator == operators.and_:
                found.extend(self._extract_table_criteria(c.clauses, target_table))
            elif isinstance(c, BinaryExpression):
                lref = _extract_column_ref(c.left)
                if lref and lref[0] == target_table:
                    found.append(c)
        return found

    def _eval_sync(
        self,
        expr: Any,
        row: Dict[str, Any],
        table: str,
        subquery_sets: Dict[int, Set[Any]],
        exists_sets: Dict[int, Tuple[str, Set[Any]]],
        model_cls: Type[Any],
    ) -> bool:
        expr = _unwrap_grouping(expr)
        if isinstance(expr, BooleanClauseList):
            if expr.operator == operators.and_:
                return all(self._eval_sync(c, row, table, subquery_sets, exists_sets, model_cls) for c in expr.clauses)
            if expr.operator == operators.or_:
                return any(self._eval_sync(c, row, table, subquery_sets, exists_sets, model_cls) for c in expr.clauses)
        if isinstance(expr, Exists):
            if id(expr) in exists_sets:
                outer_col, valid_ids = exists_sets[id(expr)]
                return _normalize_compare_value(row.get(outer_col)) in valid_ids
            return True
        if isinstance(expr, BinaryExpression):
            lref = _extract_column_ref(expr.left)
            if not lref or lref[0] != table:
                # Belongs to a joined table (already handled in joined_row_filters)
                return True
            col_name = lref[1]
            col_obj = inspect(model_cls).local_table.columns.get(col_name)
            raw_val = row.get(col_name)
            row_val = _normalize_compare_value(
                _deserialize_column(col_obj, raw_val) if col_obj is not None else raw_val
            )

            if expr.operator == operators.in_op:
                if id(expr) in subquery_sets:
                    return row_val in subquery_sets[id(expr)]
                ok, lit = _extract_literal(expr.right)
                if ok:
                    return row_val in {_normalize_compare_value(v) for v in lit}
                return True

            if expr.operator == operators.is_:
                ok, lit = _extract_literal(expr.right)
                return row_val is None if (ok and lit is None) else row_val == _normalize_compare_value(lit)

            if expr.operator == operators.is_not:
                ok, lit = _extract_literal(expr.right)
                return row_val is not None if (ok and lit is None) else row_val != _normalize_compare_value(lit)

            ok, lit = _extract_literal(expr.right)
            if not ok:
                return True
            target = _normalize_compare_value(lit)

            if expr.operator == operators.ilike_op:
                if row_val is None or target is None:
                    return False
                needle = str(target).strip("%").lower()
                return needle in str(row_val).lower()
            if expr.operator == operators.like_op:
                if row_val is None or target is None:
                    return False
                needle = str(target).strip("%")
                return needle in str(row_val)
            if expr.operator == operators.eq:
                return row_val == target
            if expr.operator == operators.ne:
                return row_val != target
            if expr.operator == operators.gt:
                return row_val is not None and row_val > target
            if expr.operator == operators.ge:
                return row_val is not None and row_val >= target
            if expr.operator == operators.lt:
                return row_val is not None and row_val < target
            if expr.operator == operators.le:
                return row_val is not None and row_val <= target
        return True

    async def _populate_meeting_defaults(self, meetings: List[Meeting]) -> None:
        if not meetings:
            return
        summary_ids = [_serialize_value(m.summary_id) for m in meetings if m.summary_id]
        summaries_by_id: Dict[str, MeetingSummary] = {}
        if summary_ids:
            s_rows = await self._fetch_table_rows("meeting_summaries", [("in", "id", summary_ids)])
            for sr in s_rows:
                s_obj = _hydrate_instance(MeetingSummary, sr)
                self._track(s_obj)
                summaries_by_id[str(s_obj.id)] = s_obj

        transcript_ids = [_serialize_value(m.transcript_id) for m in meetings if m.transcript_id]
        transcripts_by_id: Dict[str, Transcript] = {}
        if transcript_ids:
            t_rows = await self._fetch_table_rows("transcripts", [("in", "id", transcript_ids)])
            for tr in t_rows:
                t_obj = _hydrate_instance(Transcript, tr)
                self._track(t_obj)
                transcripts_by_id[str(t_obj.id)] = t_obj

        for m in meetings:
            set_committed_value(m, "summary", summaries_by_id.get(str(m.summary_id)) if m.summary_id else None)
            set_committed_value(m, "transcript", transcripts_by_id.get(str(m.transcript_id)) if m.transcript_id else None)
            if "participants" not in m.__dict__:
                set_committed_value(m, "participants", [])

    async def _apply_selectinloads(self, objects: List[Any], stmt: Select) -> None:
        if not objects:
            return
        for opt in stmt._with_options:
            path = getattr(opt, "path", ())
            if not path:
                continue
            await self._load_path(objects, list(path))
        if isinstance(objects[0], Meeting):
            await self._populate_meeting_defaults(objects)

    async def _load_path(self, parents: List[Any], path_tokens: List[Any]) -> None:
        # Path tokens alternate: [Mapper, Relationship, Mapper, Relationship, ...]
        idx = 0
        current_objs = parents
        while idx + 1 < len(path_tokens) and current_objs:
            rel_prop = path_tokens[idx + 1]
            if not isinstance(rel_prop, RelationshipProperty):
                break
            rel_key = rel_prop.key
            target_cls = rel_prop.mapper.class_
            target_table = inspect(target_cls).local_table.name
            local_col = list(rel_prop.local_columns)[0]
            remote_col = list(rel_prop.remote_side)[0]

            parent_table = inspect(type(current_objs[0])).local_table.name
            if local_col.table.name != parent_table:
                local_col, remote_col = remote_col, local_col

            parent_keys = [
                _serialize_value(getattr(p, local_col.name))
                for p in current_objs
                if getattr(p, local_col.name, None) is not None
            ]
            if not parent_keys:
                for p in current_objs:
                    set_committed_value(p, rel_key, [] if rel_prop.uselist else None)
                break

            rows = await self._fetch_table_rows(target_table, [("in", remote_col.name, list(set(parent_keys)))])
            children = []
            grouped: Dict[str, List[Any]] = {}
            for r in rows:
                child = _hydrate_instance(target_cls, r)
                self._track(child)
                children.append(child)
                fk_val = _serialize_value(getattr(child, remote_col.name))
                grouped.setdefault(fk_val, []).append(child)

            for p in current_objs:
                pk_val = _serialize_value(getattr(p, local_col.name))
                matched = grouped.get(pk_val, [])
                if rel_prop.uselist:
                    set_committed_value(p, rel_key, matched)
                else:
                    set_committed_value(p, rel_key, matched[0] if matched else None)

            current_objs = children
            idx += 2

    async def execute(self, stmt: Any) -> SupabaseResult:
        if not isinstance(stmt, Select):
            return SupabaseResult([])

        raw_cols = stmt._raw_columns
        first_col = raw_cols[0]

        # Handle select(func.count(Model.id))
        if isinstance(first_col, FunctionElement) and first_col.name.lower() == "count":
            from_table = stmt.get_final_froms()[0].name
            model_cls = _TABLE_TO_MODEL[from_table]
            ctx = await self._prepare_context(from_table, stmt)
            push = self._collect_push_filters(from_table, stmt._where_criteria)
            rows = await self._fetch_table_rows(from_table, push)
            count = 0
            for r in rows:
                if any(_normalize_compare_value(r.get(col)) not in keys for col, keys in ctx["joined_row_filters"]):
                    continue
                if all(self._eval_sync(c, r, from_table, ctx["subquery_sets"], ctx["exists_sets"], model_cls) for c in stmt._where_criteria):
                    count += 1
            return SupabaseResult([count])

        # Determine target model & whether scalar column or full model
        scalar_col_name: Optional[str] = None
        if hasattr(first_col, "table") and hasattr(first_col, "name") and not hasattr(first_col, "columns"):
            # Individual Column / InstrumentedAttribute (e.g. select(Commitment.id))
            from_table = first_col.table.name
            scalar_col_name = first_col.name
        else:
            froms = stmt.get_final_froms()
            from_table = froms[0].name

        model_cls = _TABLE_TO_MODEL[from_table]
        ctx = await self._prepare_context(from_table, stmt)
        push = self._collect_push_filters(from_table, stmt._where_criteria)
        rows = await self._fetch_table_rows(from_table, push)

        filtered_rows: List[Dict[str, Any]] = []
        for r in rows:
            if any(_normalize_compare_value(r.get(col)) not in keys for col, keys in ctx["joined_row_filters"]):
                continue
            if all(self._eval_sync(c, r, from_table, ctx["subquery_sets"], ctx["exists_sets"], model_cls) for c in stmt._where_criteria):
                filtered_rows.append(r)

        # Deduplicate by primary key if joins produced duplicates
        seen_ids = set()
        deduped_rows: List[Dict[str, Any]] = []
        for r in filtered_rows:
            rid = r.get("id")
            if rid is not None and rid in seen_ids:
                continue
            if rid is not None:
                seen_ids.add(rid)
            deduped_rows.append(r)

        objects = [_hydrate_instance(model_cls, r) for r in deduped_rows]
        for obj in objects:
            self._track(obj)

        # Order by
        for ob in reversed(stmt._order_by_clauses):
            reverse = False
            col_expr = ob
            if isinstance(ob, UnaryExpression):
                reverse = ob.modifier == operators.desc_op
                col_expr = ob.element
            cref = _extract_column_ref(col_expr)
            if cref and cref[0] == from_table:
                col_name = cref[1]
                objects.sort(
                    key=lambda o, cn=col_name: (getattr(o, cn, None) is None, _normalize_compare_value(getattr(o, cn, None)) or ""),
                    reverse=reverse,
                )

        # Offset & Limit
        offset_val = stmt._offset_clause.value if stmt._offset_clause is not None and hasattr(stmt._offset_clause, "value") else 0
        limit_val = stmt._limit_clause.value if stmt._limit_clause is not None and hasattr(stmt._limit_clause, "value") else None
        if offset_val:
            objects = objects[int(offset_val):]
        if limit_val is not None:
            objects = objects[: int(limit_val)]

        if scalar_col_name is not None:
            return SupabaseResult([getattr(o, scalar_col_name) for o in objects])

        await self._apply_selectinloads(objects, stmt)
        return SupabaseResult(objects)
