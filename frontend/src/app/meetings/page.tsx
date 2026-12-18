"use client"

import { useEffect, useState } from "react"
import { Plus, Search, Calendar, User } from "lucide-react"
import Link from "next/link"
import { api, Meeting } from "@/lib/api"
import { Button } from "@/components/ui/button"

export default function MeetingsPage() {
  const [meetings, setMeetings] = useState<Meeting[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState("")

  useEffect(() => {
    loadMeetings()
  }, [search])

  async function loadMeetings() {
    setLoading(true)
    try {
      const res = await api.getMeetings({ search, limit: 100 })
      const data = await res.json()
      setMeetings(data)
    } catch {
      setMeetings([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-50">Meetings</h1>
          <p className="text-navy-400 mt-1">Schedule and track your meetings</p>
        </div>
        <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white">
          <Link href="/meetings/new">
            <Plus className="mr-2 w-4 h-4" /> Create Meeting
          </Link>
        </Button>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search meetings..."
          className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      </div>

      {!meetings.length ? (
        <div className="text-center py-16">
          <div className="w-16 h-16 rounded-full bg-navy-800/50 flex items-center justify-center mx-auto mb-4 text-navy-600">
            <Calendar className="w-8 h-8" />
          </div>
          <h3 className="text-lg font-medium text-navy-300 mb-2">No meetings yet</h3>
          <p className="text-navy-500 text-sm mb-6">
            {search ? "No meetings match your search" : "Create your first meeting to get started"}
          </p>
          {!search && (
            <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white">
              <Link href="/meetings/new">
                <Plus className="mr-2 w-4 h-4" /> Create Meeting
              </Link>
            </Button>
          )}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-navy-800 text-navy-400 text-xs uppercase tracking-wider">
                <th className="pb-3 font-medium">Title</th>
                <th className="pb-3 font-medium">Date & Time</th>
                <th className="pb-3 font-medium">Status</th>
                <th className="pb-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {meetings.map((m) => (
                <tr key={m.id} className="border-b border-navy-800 hover:bg-navy-900/50 transition-colors group">
                  <td className="py-3">
                    <Link href={`/meetings/${m.id}`} className="text-navy-200 font-medium hover:text-accent-400 transition-colors">
                      {m.title}
                    </Link>
                    <p className="text-navy-500 text-xs mt-1">{m.description || "No description"}</p>
                  </td>
                  <td className="py-3 text-navy-400 text-sm">
                    {new Date(m.meeting_date).toLocaleString([], {
                      dateStyle: "medium",
                      timeStyle: "short",
                    })}
                    {(m as any).timezone ? ` (${(m as any).timezone})` : ""}
                  </td>
                  <td className="py-3">
                    <span className={`inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${
                      m.status === "completed"
                        ? "bg-green-900/30 text-green-400"
                        : m.status === "processing"
                        ? "bg-amber-900/30 text-amber-400"
                        : m.status === "failed"
                        ? "bg-red-900/30 text-red-400"
                        : "bg-navy-800 text-navy-300"
                    }`}>
                      {m.status}
                    </span>
                  </td>
                  <td className="py-3 text-right">
                    <Link href={`/meetings/${m.id}`} className="p-2 text-navy-400 hover:text-accent-400 transition-colors" title="View">
                      <User className="w-4 h-4" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}