"use client"

import { useEffect, useState } from "react"
import { Plus, Calendar, Users, FileText, Clock } from "lucide-react"
import Link from "next/link"
import { api, Contact, Meeting } from "@/lib/api"
import { Button } from "@/components/ui/button"

export default function DashboardPage() {
  const [stats, setStats] = useState<{
    total_contacts: number
    total_meetings: number
    recent_meetings: Meeting[]
    recent_summaries: any[]
  } | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.getDashboardStats()
      .then((res) => res.json())
      .then((data) => {
        setStats(data)
        setLoading(false)
      })
      .catch(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-4 text-navy-400 animate-pulse">
          <div className="w-12 h-12 rounded-full bg-navy-800" />
          <div className="w-24 h-2 rounded-full bg-navy-800" />
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-50">Dashboard</h1>
          <p className="text-navy-400 mt-1">Your meeting intelligence overview</p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link href="/tasks">View Tasks</Link>
          </Button>
          <Button asChild className="bg-accent-600 hover:bg-accent-700 text-navy-50">
            <Link href="/contacts">
              <Plus className="mr-2 w-4 h-4" /> Add Contact
            </Link>
          </Button>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <StatCard title="Total Contacts" value={stats?.total_contacts ?? 0} icon={<Users />} color="text-accent-400" />
        <StatCard title="Total Meetings" value={stats?.total_meetings ?? 0} icon={<Calendar />} color="text-blue-400" />
        <StatCard
          title="Recent Meetings"
          value={stats?.recent_meetings?.length ?? 0}
          icon={<FileText />}
          color="text-purple-400"
        />
        <StatCard
          title="AI Summaries"
          value={stats?.recent_summaries?.length ?? 0}
          icon={<Clock />}
          color="text-emerald-400"
        />
      </div>

      {/* Recent Meetings */}
      <section className="card">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold text-navy-100">Recent Meetings</h2>
          <Link href="/meetings" className="text-sm text-accent-400 hover:text-accent-300 font-medium">
            View all →
          </Link>
        </div>

        {!stats?.recent_meetings?.length ? (
          <div className="text-center py-12">
            <div className="w-16 h-16 rounded-full bg-navy-800/50 flex items-center justify-center mx-auto mb-4">
              <Calendar className="w-8 h-8 text-navy-600" />
            </div>
            <h3 className="text-navy-300 font-medium">No meetings yet</h3>
            <p className="text-navy-500 text-sm mt-1">Start by adding a contact and scheduling your first meeting.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-navy-800 text-navy-400 text-xs uppercase tracking-wider">
                  <th className="pb-3 font-medium">Meeting</th>
                  <th className="pb-3 font-medium">Date</th>
                  <th className="pb-3 font-medium">Status</th>
                  <th className="pb-3 font-medium">Summary</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_meetings.map((m) => (
                  <tr key={m.id} className="border-b border-navy-800 hover:bg-navy-900/50 transition-colors">
                    <td className="py-3 text-navy-200 font-medium">
                      <Link href={`/meetings/${m.id}`} className="hover:text-accent-400 transition-colors">
                        {m.title}
                      </Link>
                    </td>
                    <td className="py-3 text-navy-400 text-sm">{new Date(m.meeting_date).toLocaleDateString()}</td>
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
                    <td className="py-3">
                      {m.summary_id ? (
                        <span className="text-accent-400 text-sm">Available</span>
                      ) : (
                        <span className="text-navy-500 text-sm">None</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Empty state actions */}
      {!stats?.total_contacts && !stats?.total_meetings && (
        <div className="card text-center py-16">
          <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-accent-400">
            <Plus className="w-12 h-12" />
          </div>
          <h3 className="text-xl font-bold text-navy-50 mb-2">Get started with MeetMind</h3>
          <p className="text-navy-400 text-sm mb-8 max-w-xs mx-auto">
            Your memory starts here. Add your first contact, create a meeting, and upload a transcript to begin building persistent relationship memory.
          </p>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3">
              <Link href="/contacts">
                <Users className="mr-2 w-4 h-4" /> Add Contact
              </Link>
            </Button>
            <Button asChild variant="outline" className="px-6 py-3">
              <Link href="/meetings">
                <Calendar className="mr-2 w-4 h-4" /> Create Meeting
              </Link>
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}

function StatCard({
  title,
  value,
  icon,
  color,
}: {
  title: string
  value: number
  icon: React.ReactElement
  color: string
}) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-2">
        <div className={`p-2 rounded-lg bg-navy-800/50 ${color}`}>{icon}</div>
        <div className="text-right">
          <p className="text-xs font-medium text-navy-400 uppercase">{title}</p>
          <p className="text-2xl font-bold text-navy-50">{value}</p>
        </div>
      </div>
    </div>
  )
}