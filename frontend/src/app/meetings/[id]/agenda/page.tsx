"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import {
  Plus, Trash2, Edit2, GripVertical, CheckCircle, XCircle,
  AlertTriangle, Clock, Brain, ListOrdered
} from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"

export default function MeetingAgendaPage() {
  const router = useRouter()
  const id = (router as any).query?.id || ""

  const [meeting, setMeeting] = useState<any>(null)
  const [agenda, setAgenda] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [newItem, setNewItem] = useState({ description: "", reason: "" })

  useEffect(() => {
    loadData()
  }, [id])

  const loadData = async () => {
    setLoading(true)
    try {
      const [mRes, aRes] = await Promise.all([
        api.getMeeting(id),
        api.getAgenda(id),
      ])
      setMeeting(await mRes.json())
      if (aRes.ok) setAgenda(await aRes.json())
    } catch (e) {
      // Agenda might not exist yet
      const mRes = await api.getMeeting(id)
      setMeeting(await mRes.json())
    } finally {
      setLoading(false)
    }
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const res = await api.generateAgenda(id, { purpose: meeting.description })
      if (!res.ok) throw new Error("Failed to generate agenda")
      setAgenda(await res.json())
    } catch (e: any) {
      alert(e.message)
    } finally {
      setGenerating(false)
    }
  }

  const handleAddItem = async () => {
    if (!newItem.description.trim()) return
    if (!agenda) {
      // Create agenda first
      const res = await api.generateAgenda(id, { purpose: meeting.description })
      if (res.ok) {
        setAgenda(await res.json())
      }
      return
    }
    // Add item to existing agenda
    const res = await api.createAgendaItem(agenda.id, newItem)
    if (res.ok) {
      setAgenda({ ...agenda, items: [...(agenda.items || []), await res.json()] })
      setNewItem({ description: "", reason: "" })
    }
  }

  const handleUpdateItem = async (itemId: string, updates: any) => {
    try {
      await api.updateAgendaItem(itemId, updates)
      setAgenda({
        ...agenda,
        items: agenda.items.map((item: any) =>
          item.id === itemId ? { ...item, ...updates } : item
        ),
      })
    } catch (e) {
      alert("Failed to update item")
    }
  }

  const handleDeleteItem = async (itemId: string) => {
    try {
      await api.deleteAgendaItem(itemId)
      setAgenda({
        ...agenda,
        items: agenda.items.filter((item: any) => item.id !== itemId),
      })
    } catch (e) {
      alert("Failed to delete item")
    }
  }

  const handleReorder = (itemId: string, direction: "up" | "down") => {
    const items = [...agenda.items]
    const index = items.findIndex((item: any) => item.id === itemId)
    if (index === -1) return
    const newIndex = direction === "up" ? index - 1 : index + 1
    if (newIndex < 0 || newIndex >= items.length) return
    ;[items[index], items[newIndex]] = [items[newIndex], items[index]]
    setAgenda({ ...agenda, items })
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  if (!meeting) {
    return <div className="text-center py-20 text-navy-400">Meeting not found.</div>
  }

  const items = agenda?.items || []

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-6">
      <div className="flex items-center justify-between">
        <Button asChild variant="outline">
          <Link href={`/meetings/${id}`}>
            Back to meeting
          </Link>
        </Button>
      </div>

      <div className="card">
        <div className="mb-6">
          <div className="flex items-center justify-between mb-2">
            <div>
              <h2 className="text-xl font-bold text-navy-50 flex items-center gap-2">
                <ListOrdered className="w-6 h-6" /> Meeting Agenda
              </h2>
              <p className="text-navy-400 text-sm mt-1">{meeting.title}</p>
            </div>
            {!agenda && (
              <Button
                onClick={handleGenerate}
                disabled={generating}
                className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3"
              >
                {generating ? (
                  <><Brain className="mr-2 w-4 h-4 animate-spin" />Generating...</>
                ) : (
                  <><Brain className="mr-2 w-4 h-4" />Generate Smart Agenda</>
                )}
              </Button>
            )}
          </div>
        </div>

        {!agenda ? (
          <div className="text-center py-16">
            <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-navy-600">
              <ListOrdered className="w-10 h-10" />
            </div>
            <h3 className="text-lg font-medium text-navy-300 mb-2">No agenda yet</h3>
            <p className="text-navy-500 text-sm mb-6">
              Generate a smart agenda based on historical context, pending commitments, and unresolved topics.
            </p>
            <Button
              onClick={handleGenerate}
              disabled={generating}
              className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3"
            >
              {generating ? (
                <><Brain className="mr-2 w-4 h-4 animate-spin" />Generating...</>
              ) : (
                <><Brain className="mr-2 w-4 h-4" />Generate Smart Agenda</>
              )}
            </Button>
          </div>
        ) : (
          <>
            <div className="mb-6 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-navy-300">
                Agenda Items ({items.length})
              </h3>
              <span className={`px-2 py-1 rounded text-xs font-medium ${
                agenda.status === "finalized" ? "bg-green-900/30 text-green-400" :
                agenda.status === "completed" ? "bg-blue-900/30 text-blue-400" :
                "bg-amber-900/30 text-amber-400"
              }`}>
                {agenda.status}
              </span>
            </div>

            <div className="space-y-3 mb-6">
              {items.map((item: any, index: number) => (
                <AgendaItemCard
                  key={item.id}
                  item={item}
                  index={index}
                  total={items.length}
                  onUpdate={handleUpdateItem}
                  onDelete={handleDeleteItem}
                  onReorder={handleReorder}
                />
              ))}
            </div>

            <div className="border-t border-navy-800 pt-6">
              <h4 className="text-sm font-medium text-navy-300 mb-3">Add New Item</h4>
              <div className="flex gap-3">
                <input
                  type="text"
                  value={newItem.description}
                  onChange={(e) => setNewItem({ ...newItem, description: e.target.value })}
                  placeholder="Agenda item description"
                  className="flex-1 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
                <input
                  type="text"
                  value={newItem.reason}
                  onChange={(e) => setNewItem({ ...newItem, reason: e.target.value })}
                  placeholder="Reason / source reference"
                  className="w-64 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
                <Button onClick={handleAddItem} className="bg-navy-600 hover:bg-navy-700">
                  <Plus className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

function AgendaItemCard({
  item, index, total, onUpdate, onDelete, onReorder
}: any) {
  return (
    <div className={`p-4 rounded-lg border transition-colors ${
      item.status === "discussed" ? "bg-green-900/20 border-green-800" :
      item.status === "skipped" ? "bg-red-900/20 border-red-800" :
      "bg-navy-900 border-navy-800"
    }`}>
      <div className="flex items-start gap-4">
        <div className="flex flex-col items-center gap-1 shrink-0">
          <span className="text-xs font-medium text-navy-500 w-8 text-center">{index + 1}</span>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => index > 0 && onReorder(item.id, "up")}
            disabled={index === 0}
            className="p-1 h-6 w-6"
          >
            <ChevronRight className="w-3 h-3 rotate-90" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => index < total - 1 && onReorder(item.id, "down")}
            disabled={index === total - 1}
            className="p-1 h-6 w-6"
          >
            <ChevronRight className="w-3 h-3 -rotate-90" />
          </Button>
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <input
              type="text"
              value={item.description}
              onChange={(e) => onUpdate(item.id, { description: e.target.value })}
              className="flex-1 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
            />
            <select
              value={item.status}
              onChange={(e) => onUpdate(item.id, { status: e.target.value })}
              className="rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500 text-sm"
            >
              <option value="pending">Pending</option>
              <option value="discussed">Discussed</option>
              <option value="skipped">Skipped</option>
            </select>
          </div>
          <input
            type="text"
            value={item.reason || ""}
            onChange={(e) => onUpdate(item.id, { reason: e.target.value })}
            placeholder="Reason / source reference"
            className="text-sm rounded-lg border border-navy-700 bg-navy-950 text-navy-400 placeholder-navy-600 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500 mt-2"
          />
        </div>

        <div className="flex gap-1 shrink-0">
          <Button size="sm" variant="ghost" onClick={() => onDelete(item.id)} className="text-red-400 hover:bg-red-600/10">
            <Trash2 className="w-4 h-4" />
          </Button>
        </div>
      </div>
    </div>
  )
}