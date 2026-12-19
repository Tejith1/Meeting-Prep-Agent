"use client"

import { useEffect, useMemo, useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import {
  CheckSquare,
  Search,
  Plus,
  Trash2,
  Calendar,
  User,
  AlertTriangle,
  Clock,
  CheckCircle2,
  Flag,
  MessageCircle,
  CalendarClock,
  List,
} from "lucide-react"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"
import {
  categoryBadgeClass,
  taskTypeMeta,
  TASK_CATEGORIES,
  TASK_STATUSES,
  TASK_TYPES,
} from "@/lib/task-utils"

const CATEGORIES = [...TASK_CATEGORIES]
const STATUSES = [...TASK_STATUSES]

export default function TasksPage() {
  const router = useRouter()
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [tasks, setTasks] = useState<any[]>([])
  const [schedule, setSchedule] = useState<any>(null)
  const [contacts, setContacts] = useState<any[]>([])
  const [meetings, setMeetings] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  const [viewMode, setViewMode] = useState<"schedule" | "list">("schedule")
  const [search, setSearch] = useState("")
  const [typeFilter, setTypeFilter] = useState("")
  const [statusFilter, setStatusFilter] = useState("")
  const [categoryFilter, setCategoryFilter] = useState("")
  const [ownerFilter, setOwnerFilter] = useState("")

  // Quick create task state
  const [showNew, setShowNew] = useState(false)
  const [newDesc, setNewDesc] = useState("")
  const [newType, setNewType] = useState("assigned")
  const [newMeetingId, setNewMeetingId] = useState("")
  const [newCategory, setNewCategory] = useState("follow_up")
  const [newOwnerId, setNewOwnerId] = useState("")
  const [newPriority, setNewPriority] = useState(3)
  const [newDeadline, setNewDeadline] = useState("")
  const [newMinutes, setNewMinutes] = useState(30)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn) {
      loadAll()
    }
  }, [isLoggedIn, authLoading, router])

  async function loadAll() {
    setLoading(true)
    try {
      const [tRes, sRes, cRes, mRes] = await Promise.all([
        api.getAllActionItems(),
        api.getTaskSchedule(),
        api.getContacts({ limit: 100 }),
        api.getMeetings({ limit: 100 }),
      ])
      if (tRes.ok) setTasks(await tRes.json())
      if (sRes.ok) setSchedule(await sRes.json())
      if (cRes.ok) setContacts(await cRes.json())
      if (mRes.ok) {
        const ms = await mRes.json()
        setMeetings(ms)
        if (ms.length && !newMeetingId) setNewMeetingId(ms[0].id)
      }
    } catch (e) {
      console.error("Failed to load tasks:", e)
    } finally {
      setLoading(false)
    }
  }

  async function refreshSchedule() {
    const sRes = await api.getTaskSchedule().catch(() => null)
    if (sRes && sRes.ok) setSchedule(await sRes.json())
  }

  async function updateTask(id: string, patch: any) {
    try {
      const res = await api.updateActionItem(id, patch)
      if (res.ok) {
        const updated = await res.json()
        setTasks((prev) => prev.map((t) => (t.id === id ? updated : t)))
        refreshSchedule()
      }
    } catch (e) {
      console.error("Failed to update task:", e)
    }
  }

  async function deleteTask(id: string) {
    if (!confirm("Delete this item?")) return
    try {
      const res = await api.deleteActionItem(id)
      if (res.ok || res.status === 204) {
        setTasks((prev) => prev.filter((t) => t.id !== id))
        refreshSchedule()
      }
    } catch {}
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    if (!newDesc.trim() || !newMeetingId) return
    setSaving(true)
    try {
      const res = await api.createActionItem({
        meeting_id: newMeetingId,
        description: newDesc.trim(),
        task_type: newType,
        category: newCategory,
        owner_id: newOwnerId || null,
        priority: newPriority,
        estimated_minutes: newMinutes,
        deadline: newDeadline ? new Date(newDeadline).toISOString() : null,
        status: "pending",
      })
      if (res.ok) {
        const created = await res.json()
        setTasks((prev) => [created, ...prev])
        setNewDesc("")
        setNewDeadline("")
        setShowNew(false)
        refreshSchedule()
      }
    } finally {
      setSaving(false)
    }
  }

  const filtered = useMemo(() => {
    return tasks.filter((t) => {
      if (typeFilter && (t.task_type || "assigned") !== typeFilter) return false
      if (statusFilter === "overdue" && !t.is_overdue) return false
      if (statusFilter && statusFilter !== "overdue" && t.status !== statusFilter) return false
      if (categoryFilter && (t.category || "other") !== categoryFilter) return false
      if (ownerFilter === "unassigned" && t.owner_id) return false
      if (ownerFilter && ownerFilter !== "unassigned" && t.owner_id !== ownerFilter) return false
      if (search.trim()) {
        const q = search.trim().toLowerCase()
        const hay = `${t.description} ${t.owner_name || ""} ${t.meeting_title || ""} ${t.category || ""} ${t.task_type || ""}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [tasks, typeFilter, statusFilter, categoryFilter, ownerFilter, search])

  const stats = useMemo(() => {
    const total = tasks.length
    const assigned = tasks.filter((t) => (t.task_type || "assigned") === "assigned").length
    const discussed = tasks.filter((t) => t.task_type === "discussed").length
    const milestones = tasks.filter((t) => t.task_type === "milestone").length
    const completed = tasks.filter((t) => t.status === "completed").length
    const overdue = tasks.filter((t) => t.is_overdue).length
    const avgProgress = total
      ? Math.round(tasks.reduce((sum, t) => sum + (t.progress_percent ?? 0), 0) / total)
      : 0
    return { total, assigned, discussed, milestones, completed, overdue, avgProgress }
  }, [tasks])

  if (loading || authLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-50 flex items-center gap-2">
            <CheckSquare className="w-6 h-6 text-accent-400" /> Tasks, Milestones &amp; Schedule
          </h1>
          <p className="text-navy-400 mt-1">
            Auto-classified from meeting transcripts into assigned tasks, discussed tasks, and milestones — with a prioritized what-to-do schedule
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex rounded-lg border border-navy-700 bg-navy-950 p-1 text-xs">
            <button
              onClick={() => setViewMode("schedule")}
              className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                viewMode === "schedule" ? "bg-accent-600 text-white" : "text-navy-300 hover:text-white"
              }`}
            >
              <CalendarClock className="w-3.5 h-3.5" /> Schedule View
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 ${
                viewMode === "list" ? "bg-accent-600 text-white" : "text-navy-300 hover:text-white"
              }`}
            >
              <List className="w-3.5 h-3.5" /> List View
            </button>
          </div>
          <Button onClick={() => setShowNew(!showNew)} className="bg-accent-600 hover:bg-accent-700 text-white">
            <Plus className="mr-2 w-4 h-4" /> Add Item
          </Button>
        </div>
      </div>

      {/* Classification Summary Tiles */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
        <StatTile label="Total" value={stats.total} icon={<CheckSquare className="w-4 h-4 text-navy-300" />} />
        <StatTile label="Assigned Tasks" value={stats.assigned} icon={<User className="w-4 h-4 text-emerald-400" />} />
        <StatTile label="Discussed Tasks" value={stats.discussed} icon={<MessageCircle className="w-4 h-4 text-sky-400" />} />
        <StatTile label="Milestones" value={stats.milestones} icon={<Flag className="w-4 h-4 text-fuchsia-400" />} />
        <StatTile label="Completed" value={stats.completed} icon={<CheckCircle2 className="w-4 h-4 text-emerald-400" />} />
        <StatTile label="Overdue" value={stats.overdue} icon={<AlertTriangle className="w-4 h-4 text-red-400" />} />
      </div>

      {/* Overall progress + total planned time */}
      <div className="card p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm mb-2">
          <span className="text-navy-300 font-medium">Overall Completion Progress</span>
          <div className="flex items-center gap-4">
            {schedule?.summary?.estimated_total_minutes > 0 && (
              <span className="text-xs text-navy-400 flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" />
                Est. open workload: {Math.floor(schedule.summary.estimated_total_minutes / 60)}h{" "}
                {schedule.summary.estimated_total_minutes % 60}m
              </span>
            )}
            <span className="text-accent-400 font-semibold">{stats.avgProgress}%</span>
          </div>
        </div>
        <div className="h-2.5 w-full rounded-full bg-navy-800 overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-accent-600 to-emerald-500 transition-all duration-300"
            style={{ width: `${stats.avgProgress}%` }}
          />
        </div>
      </div>

      {/* Quick Create Form */}
      {showNew && (
        <form onSubmit={handleCreate} className="card p-5 space-y-4 border border-accent-700/40">
          <h3 className="text-sm font-semibold text-navy-100">Add Assigned Task, Discussed Task, or Milestone</h3>
          <input
            type="text"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            placeholder="Describe the task or milestone..."
            required
            className="w-full px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 text-sm"
          />
          <div className="grid grid-cols-1 md:grid-cols-6 gap-3">
            <select
              value={newType}
              onChange={(e) => setNewType(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value="assigned">Assigned Task</option>
              <option value="discussed">Discussed Task</option>
              <option value="milestone">Milestone</option>
            </select>
            <select
              value={newMeetingId}
              onChange={(e) => setNewMeetingId(e.target.value)}
              required
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              {meetings.map((m) => (
                <option key={m.id} value={m.id}>{m.title}</option>
              ))}
            </select>
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{c.replace("_", " ")}</option>
              ))}
            </select>
            <select
              value={newOwnerId}
              onChange={(e) => setNewOwnerId(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value="">Unassigned</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>{c.full_name}</option>
              ))}
            </select>
            <input
              type="date"
              value={newDeadline}
              onChange={(e) => setNewDeadline(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            />
            <input
              type="number"
              min={5}
              max={480}
              step={5}
              value={newMinutes}
              onChange={(e) => setNewMinutes(Number(e.target.value) || 30)}
              placeholder="Est. mins"
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowNew(false)}>Cancel</Button>
            <Button type="submit" disabled={saving || !meetings.length} className="bg-accent-600 hover:bg-accent-700 text-white">
              {saving ? "Saving..." : "Save Item"}
            </Button>
          </div>
        </form>
      )}

      {/* SCHEDULE VIEW ("What To Do") */}
      {viewMode === "schedule" && schedule?.buckets && (
        <div className="space-y-5">
          {[
            { key: "overdue", title: "Overdue — Do First", color: "border-red-700/60 bg-red-950/15", empty: null },
            { key: "today", title: "Today's Plan", color: "border-amber-700/60 bg-amber-950/10", empty: "No tasks due today." },
            { key: "tomorrow", title: "Tomorrow", color: "border-accent-700/50", empty: null },
            { key: "this_week", title: "This Week (Next 7 Days)", color: "border-navy-700", empty: null },
            { key: "milestones", title: "Milestones Timeline", color: "border-fuchsia-700/60 bg-fuchsia-950/10", empty: "No milestones extracted yet." },
            { key: "unscheduled", title: "Unscheduled & Discussed Tasks (Needs Date / Owner)", color: "border-sky-700/50 bg-sky-950/10", empty: null },
            { key: "later", title: "Later / Upcoming", color: "border-navy-800", empty: null },
          ].map(({ key, title, color, empty }) => {
            const list: any[] = schedule.buckets[key] || []
            if (!list.length && !empty) return null
            return (
              <section key={key} className={`card border ${color} space-y-3`}>
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-bold text-navy-50">{title}</h2>
                  <span className="text-xs text-navy-400">{list.length} item(s)</span>
                </div>
                {list.length === 0 ? (
                  <p className="text-sm text-navy-500">{empty}</p>
                ) : (
                  <div className="space-y-2.5">
                    {list.map((task) => (
                      <TaskCard
                        key={`${key}-${task.id}`}
                        task={task}
                        contacts={contacts}
                        onUpdate={updateTask}
                        onDelete={deleteTask}
                        showSlot
                      />
                    ))}
                  </div>
                )}
              </section>
            )
          })}
        </div>
      )}

      {/* LIST VIEW */}
      {viewMode === "list" && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search..."
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 text-sm"
              />
            </div>
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value="">All types</option>
              <option value="assigned">Assigned Tasks</option>
              <option value="discussed">Discussed Tasks</option>
              <option value="milestone">Milestones</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value="">All statuses</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>{s.replace("_", " ")}</option>
              ))}
              <option value="overdue">overdue</option>
            </select>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value="">All categories</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>{c.replace("_", " ")}</option>
              ))}
            </select>
            <select
              value={ownerFilter}
              onChange={(e) => setOwnerFilter(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value="">All assignees</option>
              <option value="unassigned">Unassigned</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>{c.full_name}</option>
              ))}
            </select>
          </div>

          {!filtered.length ? (
            <div className="card text-center py-16">
              <CheckSquare className="w-10 h-10 text-navy-600 mx-auto mb-3" />
              <h3 className="text-lg font-medium text-navy-300">No items found</h3>
              <p className="text-navy-500 text-sm mt-1">
                Process any meeting transcript to automatically classify assigned tasks, discussed tasks, and milestones.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {filtered.map((task) => (
                <TaskCard
                  key={task.id}
                  task={task}
                  contacts={contacts}
                  onUpdate={updateTask}
                  onDelete={deleteTask}
                />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}

function TaskCard({
  task,
  contacts,
  onUpdate,
  onDelete,
  showSlot = false,
}: {
  task: any
  contacts: any[]
  onUpdate: (id: string, patch: any) => void
  onDelete: (id: string) => void
  showSlot?: boolean
}) {
  const tm = taskTypeMeta(task.task_type)
  return (
    <div
      className={`p-3.5 rounded-lg border transition-colors ${
        task.is_overdue
          ? "border-red-800/70 bg-red-950/15"
          : task.status === "completed"
          ? "border-emerald-800/50 bg-emerald-950/10"
          : "border-navy-800 bg-navy-900/70"
      }`}
    >
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${tm.badgeClass}`}>
              {tm.label}
            </span>
            <span className={`px-2 py-0.5 rounded border text-[11px] font-medium capitalize ${categoryBadgeClass(task.category)}`}>
              {(task.category || "other").replace("_", " ")}
            </span>
            <span className="px-2 py-0.5 rounded bg-navy-800 text-navy-300 text-[11px]">
              P{task.priority}
            </span>
            {showSlot && task.suggested_slot && (
              <span className="px-2 py-0.5 rounded bg-accent-900/40 text-accent-300 text-[11px] flex items-center gap-1">
                <Clock className="w-3 h-3" /> {task.suggested_slot}
                {task.estimated_minutes ? ` · ~${task.estimated_minutes}m` : ""}
              </span>
            )}
            {task.is_overdue && (
              <span className="px-2 py-0.5 rounded bg-red-900/50 text-red-300 text-[11px] flex items-center gap-1">
                <AlertTriangle className="w-3 h-3" /> Overdue
              </span>
            )}
            {task.meeting_title && (
              <Link href={`/meetings/${task.meeting_id}`} className="text-[11px] text-accent-400 hover:underline flex items-center gap-1">
                <Calendar className="w-3 h-3" /> {task.meeting_title}
              </Link>
            )}
          </div>
          <p className={`text-sm font-medium ${task.status === "completed" ? "line-through text-navy-500" : "text-navy-100"}`}>
            {task.description}
          </p>
          {task.source_excerpt && (
            <p className="text-xs text-navy-500 italic">“{task.source_excerpt}”</p>
          )}
          <div className="flex items-center gap-3">
            <div className="flex-1 max-w-[160px] h-1.5 rounded-full bg-navy-800 overflow-hidden">
              <div
                className={`h-full ${task.status === "completed" ? "bg-emerald-500" : task.is_overdue ? "bg-red-500" : "bg-accent-500"}`}
                style={{ width: `${task.progress_percent ?? 0}%` }}
              />
            </div>
            <span className="text-xs text-navy-400">{task.progress_percent ?? 0}%</span>
            {task.deadline && (
              <span className="text-xs text-navy-400">Due {new Date(task.deadline).toLocaleDateString()}</span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <select
            value={task.task_type || "assigned"}
            onChange={(e) => onUpdate(task.id, { task_type: e.target.value })}
            className="px-2 py-1.5 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
            title="Reclassify item"
          >
            {TASK_TYPES.map((tt) => (
              <option key={tt} value={tt}>
                {tt === "milestone" ? "Milestone" : tt === "discussed" ? "Discussed" : "Assigned"}
              </option>
            ))}
          </select>

          <select
            value={task.owner_id || ""}
            onChange={(e) => onUpdate(task.id, { owner_id: e.target.value || null })}
            className="px-2 py-1.5 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
          >
            <option value="">{task.owner_name ? `${task.owner_name} (unlinked)` : "Unassigned"}</option>
            {contacts.map((c) => (
              <option key={c.id} value={c.id}>{c.full_name}</option>
            ))}
          </select>

          <select
            value={task.status}
            onChange={(e) => onUpdate(task.id, { status: e.target.value })}
            className="px-2 py-1.5 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs capitalize"
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>{s.replace("_", " ")}</option>
            ))}
          </select>

          <Button variant="ghost" size="sm" onClick={() => onDelete(task.id)} className="text-navy-500 hover:text-red-400">
            <Trash2 className="w-4 h-4" />
          </Button>
        </div>
      </div>
    </div>
  )
}

function StatTile({ label, value, icon }: { label: string; value: number; icon: React.ReactNode }) {
  return (
    <div className="card p-3.5 flex items-center justify-between">
      <div>
        <p className="text-[11px] text-navy-400 uppercase font-medium">{label}</p>
        <p className="text-xl font-bold text-navy-50 mt-0.5">{value}</p>
      </div>
      <div className="p-2 rounded-lg bg-navy-800/60">{icon}</div>
    </div>
  )
}
