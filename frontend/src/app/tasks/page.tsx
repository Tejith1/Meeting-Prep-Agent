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
  CircleDot,
} from "lucide-react"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"
import { categoryBadgeClass, TASK_CATEGORIES, TASK_STATUSES } from "@/lib/task-utils"

const CATEGORIES = [...TASK_CATEGORIES]
const STATUSES = [...TASK_STATUSES]

export default function TasksPage() {
  const router = useRouter()
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [tasks, setTasks] = useState<any[]>([])
  const [contacts, setContacts] = useState<any[]>([])
  const [meetings, setMeetings] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("")
  const [categoryFilter, setCategoryFilter] = useState("")
  const [ownerFilter, setOwnerFilter] = useState("")

  // Quick create task state
  const [showNew, setShowNew] = useState(false)
  const [newDesc, setNewDesc] = useState("")
  const [newMeetingId, setNewMeetingId] = useState("")
  const [newCategory, setNewCategory] = useState("follow_up")
  const [newOwnerId, setNewOwnerId] = useState("")
  const [newPriority, setNewPriority] = useState(3)
  const [newDeadline, setNewDeadline] = useState("")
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
      const [tRes, cRes, mRes] = await Promise.all([
        api.getAllActionItems(),
        api.getContacts({ limit: 100 }),
        api.getMeetings({ limit: 100 }),
      ])
      if (tRes.ok) setTasks(await tRes.json())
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

  async function updateTask(id: string, patch: any) {
    try {
      const res = await api.updateActionItem(id, patch)
      if (res.ok) {
        const updated = await res.json()
        setTasks((prev) => prev.map((t) => (t.id === id ? updated : t)))
      }
    } catch (e) {
      console.error("Failed to update task:", e)
    }
  }

  async function deleteTask(id: string) {
    if (!confirm("Delete this task?")) return
    try {
      const res = await api.deleteActionItem(id)
      if (res.ok || res.status === 204) {
        setTasks((prev) => prev.filter((t) => t.id !== id))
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
        category: newCategory,
        owner_id: newOwnerId || null,
        priority: newPriority,
        deadline: newDeadline ? new Date(newDeadline).toISOString() : null,
        status: "pending",
      })
      if (res.ok) {
        const created = await res.json()
        setTasks((prev) => [created, ...prev])
        setNewDesc("")
        setNewDeadline("")
        setShowNew(false)
      }
    } finally {
      setSaving(false)
    }
  }

  const filtered = useMemo(() => {
    return tasks.filter((t) => {
      if (statusFilter === "overdue" && !t.is_overdue) return false
      if (statusFilter && statusFilter !== "overdue" && t.status !== statusFilter) return false
      if (categoryFilter && (t.category || "other") !== categoryFilter) return false
      if (ownerFilter === "unassigned" && t.owner_id) return false
      if (ownerFilter && ownerFilter !== "unassigned" && t.owner_id !== ownerFilter) return false
      if (search.trim()) {
        const q = search.trim().toLowerCase()
        const hay = `${t.description} ${t.owner_name || ""} ${t.meeting_title || ""} ${t.category || ""}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [tasks, statusFilter, categoryFilter, ownerFilter, search])

  const stats = useMemo(() => {
    const total = tasks.length
    const completed = tasks.filter((t) => t.status === "completed").length
    const inProgress = tasks.filter((t) => t.status === "in_progress" || t.status === "review").length
    const pending = tasks.filter((t) => t.status === "pending").length
    const overdue = tasks.filter((t) => t.is_overdue).length
    const avgProgress = total
      ? Math.round(tasks.reduce((sum, t) => sum + (t.progress_percent ?? 0), 0) / total)
      : 0
    return { total, completed, inProgress, pending, overdue, avgProgress }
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
            <CheckSquare className="w-6 h-6 text-accent-400" /> Tasks &amp; Assignments Tracker
          </h1>
          <p className="text-navy-400 mt-1">
            Automatically classified from meetings and calls — assign owners, track progress, and carry open tasks into your next meeting
          </p>
        </div>
        <Button onClick={() => setShowNew(!showNew)} className="bg-accent-600 hover:bg-accent-700 text-white">
          <Plus className="mr-2 w-4 h-4" /> New Task
        </Button>
      </div>

      {/* Stats & Overall Progress */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <StatTile label="Total Tasks" value={stats.total} icon={<CheckSquare className="w-4 h-4 text-navy-300" />} />
        <StatTile label="Pending" value={stats.pending} icon={<Clock className="w-4 h-4 text-amber-400" />} />
        <StatTile label="In Progress" value={stats.inProgress} icon={<CircleDot className="w-4 h-4 text-blue-400" />} />
        <StatTile label="Completed" value={stats.completed} icon={<CheckCircle2 className="w-4 h-4 text-emerald-400" />} />
        <StatTile label="Overdue" value={stats.overdue} icon={<AlertTriangle className="w-4 h-4 text-red-400" />} />
      </div>

      <div className="card p-4">
        <div className="flex items-center justify-between text-sm mb-2">
          <span className="text-navy-300 font-medium">Overall Task Completion Progress</span>
          <span className="text-accent-400 font-semibold">{stats.avgProgress}%</span>
        </div>
        <div className="h-2.5 w-full rounded-full bg-navy-800 overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-accent-600 to-emerald-500 transition-all duration-300"
            style={{ width: `${stats.avgProgress}%` }}
          />
        </div>
      </div>

      {/* Manual Create Form */}
      {showNew && (
        <form onSubmit={handleCreate} className="card p-5 space-y-4 border border-accent-700/40">
          <h3 className="text-sm font-semibold text-navy-100">Add &amp; Assign Task</h3>
          <input
            type="text"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            placeholder="Describe the task..."
            required
            className="w-full px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 text-sm"
          />
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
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
            <select
              value={newPriority}
              onChange={(e) => setNewPriority(Number(e.target.value))}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            >
              <option value={1}>P1 - Critical</option>
              <option value={2}>P2 - High</option>
              <option value={3}>P3 - Medium</option>
              <option value={4}>P4 - Low</option>
              <option value={5}>P5 - Optional</option>
            </select>
            <input
              type="date"
              value={newDeadline}
              onChange={(e) => setNewDeadline(e.target.value)}
              className="px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-200 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowNew(false)}>Cancel</Button>
            <Button type="submit" disabled={saving || !meetings.length} className="bg-accent-600 hover:bg-accent-700 text-white">
              {saving ? "Saving..." : "Create Task"}
            </Button>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search tasks, owners, meetings..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 text-sm"
          />
        </div>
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

      {/* Tasks List */}
      {!filtered.length ? (
        <div className="card text-center py-16">
          <CheckSquare className="w-10 h-10 text-navy-600 mx-auto mb-3" />
          <h3 className="text-lg font-medium text-navy-300">No tasks found</h3>
          <p className="text-navy-500 text-sm mt-1">
            Upload, paste, or record a meeting/call transcript to automatically extract and classify tasks.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((task) => (
            <div
              key={task.id}
              className={`card p-4 border transition-colors ${
                task.is_overdue
                  ? "border-red-800/70 bg-red-950/15"
                  : task.status === "completed"
                  ? "border-emerald-800/50 bg-emerald-950/10"
                  : "border-navy-800"
              }`}
            >
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div className="flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`px-2 py-0.5 rounded border text-xs font-medium capitalize ${categoryBadgeClass(task.category)}`}>
                      {(task.category || "other").replace("_", " ")}
                    </span>
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                      task.priority <= 2 ? "bg-red-900/40 text-red-300" :
                      task.priority === 3 ? "bg-amber-900/30 text-amber-300" :
                      "bg-navy-800 text-navy-400"
                    }`}>
                      P{task.priority}
                    </span>
                    {task.is_overdue && (
                      <span className="px-2 py-0.5 rounded bg-red-900/50 text-red-300 text-xs font-medium flex items-center gap-1">
                        <AlertTriangle className="w-3 h-3" /> Overdue
                      </span>
                    )}
                    {task.meeting_title && (
                      <Link
                        href={`/meetings/${task.meeting_id}`}
                        className="text-xs text-accent-400 hover:underline flex items-center gap-1"
                      >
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
                    <div className="flex-1 max-w-xs h-1.5 rounded-full bg-navy-800 overflow-hidden">
                      <div
                        className={`h-full transition-all ${
                          task.status === "completed" ? "bg-emerald-500" :
                          task.is_overdue ? "bg-red-500" : "bg-accent-500"
                        }`}
                        style={{ width: `${task.progress_percent ?? 0}%` }}
                      />
                    </div>
                    <span className="text-xs text-navy-400">{task.progress_percent ?? 0}%</span>
                    {task.deadline && (
                      <span className="text-xs text-navy-400">
                        Due {new Date(task.deadline).toLocaleDateString()}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <div className="flex items-center gap-1.5">
                    <User className="w-3.5 h-3.5 text-navy-500" />
                    <select
                      value={task.owner_id || ""}
                      onChange={(e) => updateTask(task.id, { owner_id: e.target.value || null })}
                      className="px-2 py-1.5 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
                    >
                      <option value="">{task.owner_name ? `${task.owner_name} (unlinked)` : "Unassigned"}</option>
                      {contacts.map((c) => (
                        <option key={c.id} value={c.id}>{c.full_name}</option>
                      ))}
                    </select>
                  </div>

                  <select
                    value={task.status}
                    onChange={(e) => updateTask(task.id, { status: e.target.value })}
                    className="px-2 py-1.5 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs capitalize"
                  >
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>{s.replace("_", " ")}</option>
                    ))}
                  </select>

                  <Button variant="ghost" size="sm" onClick={() => deleteTask(task.id)} className="text-navy-500 hover:text-red-400">
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function StatTile({ label, value, icon }: { label: string; value: number; icon: React.ReactNode }) {
  return (
    <div className="card p-4 flex items-center justify-between">
      <div>
        <p className="text-xs text-navy-400 uppercase font-medium">{label}</p>
        <p className="text-2xl font-bold text-navy-50 mt-0.5">{value}</p>
      </div>
      <div className="p-2 rounded-lg bg-navy-800/60">{icon}</div>
    </div>
  )
}
