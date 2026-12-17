"use client"

import { useEffect, useState } from "react"
import { Calendar, AlertTriangle, TrendingUp, Clock, Brain } from "lucide-react"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"

export default function CommitmentChangesPage() {
  const [changes, setChanges] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadChanges()
  }, [])

  const loadChanges = async () => {
    setLoading(true)
    try {
      const res = await api.getAllChanges()
      if (res.ok) {
        setChanges(await res.json())
      }
    } catch (e) {
      console.error("Failed to load changes", e)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  if (!changes) {
    return <div className="text-center py-20 text-navy-400">Failed to load commitment changes.</div>
  }

  return (
    <div className="max-w-6xl mx-auto py-8 space-y-6">
      <div>
        <h2 className="text-xl font-bold text-navy-50 flex items-center gap-2">
          <TrendingUp className="w-6 h-6" /> Commitment Change Detection
        </h2>
        <p className="text-navy-400 text-sm mt-1">Track all commitment modifications across your meetings</p>
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
        <StatCard
          label="Changed Deadlines"
          value={changes.changed_deadlines?.length || 0}
          icon={Calendar}
          color="text-amber-400"
        />
        <StatCard
          label="Repeatedly Postponed"
          value={changes.repeatedly_postponed?.length || 0}
          icon={AlertTriangle}
          color="text-red-400"
        />
        <StatCard
          label="Completed After Deadline"
          value={changes.completed_after_deadline?.length || 0}
          icon={Clock}
          color="text-orange-400"
        />
        <StatCard
          label="Changed Owners"
          value={changes.changed_owners?.length || 0}
          icon={Brain}
          color="text-purple-400"
        />
        <StatCard
          label="Modified Requirements"
          value={changes.modified_requirements?.length || 0}
          icon={Brain}
          color="text-blue-400"
        />
        <StatCard
          label="Conflicting Statements"
          value={changes.conflicting_statements?.length || 0}
          icon={AlertTriangle}
          color="text-red-400"
        />
      </div>

      {/* Changed Deadlines */}
      {changes.changed_deadlines && changes.changed_deadlines.length > 0 && (
        <section className="card mb-6">
          <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
            <Calendar className="w-5 h-5 text-amber-400" /> Changed Deadlines
          </h3>
          <div className="space-y-3">
            {changes.changed_deadlines.map((c: any, i: number) => (
              <div key={i} className="p-4 rounded-lg bg-navy-900 border border-navy-800">
                <div className="flex items-center justify-between">
                  <div className="flex-1">
                    <p className="text-navy-200 font-medium mb-1">{c.description}</p>
                    <div className="flex items-center gap-4 text-sm text-navy-400">
                      {c.previous_deadline && (
                        <span className="text-red-400 line-through">Was: {new Date(c.previous_deadline).toLocaleDateString()}</span>
                      )}
                      {c.new_deadline && (
                        <span className="text-green-400">Now: {new Date(c.new_deadline).toLocaleDateString()}</span>
                      )}
                      <span className="text-navy-500">Source: {c.source_meeting_title || "Unknown"}</span>
                      <span className="text-navy-500">{new Date(c.changed_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Repeatedly Postponed */}
      {changes.repeatedly_postponed && changes.repeatedly_postponed.length > 0 && (
        <section className="card mb-6">
          <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-red-400" /> Repeatedly Postponed ({changes.repeatedly_postponed.length})
          </h3>
          <div className="space-y-3">
            {changes.repeatedly_postponed.map((c: any, i: number) => (
              <div key={i} className="p-4 rounded-lg bg-red-900/20 border border-red-800">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <p className="text-navy-200 font-medium mb-2">{c.description}</p>
                    <div className="flex items-center gap-4 text-sm text-navy-400 mb-2">
                      <span className="text-red-400">Changes: {c.change_count}</span>
                      {c.original_deadline && (
                        <span className="line-through">Original: {new Date(c.original_deadline).toLocaleDateString()}</span>
                      )}
                      {c.current_deadline && (
                        <span className="text-green-400">Current: {new Date(c.current_deadline).toLocaleDateString()}</span>
                      )}
                    </div>
                    <div className="space-y-1 text-xs text-navy-500">
                      {c.deadline_history?.map((d: any, idx: number) => (
                        <div key={idx}>
                          {new Date(d.changed_at).toLocaleDateString()}: {d.deadline ? new Date(d.deadline).toLocaleDateString() : "Removed"}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Conflicting Statements */}
      {changes.conflicting_statements && changes.conflicting_statements.length > 0 && (
        <section className="card mb-6">
          <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-red-400" /> Conflicting Statements
          </h3>
          <div className="space-y-3">
            {changes.conflicting_statements.map((c: any, i: number) => (
              <div key={i} className="p-4 rounded-lg bg-red-900/20 border border-red-800">
                <div className="grid md:grid-cols-2 gap-4 mb-2">
                  <div>
                    <p className="text-xs font-medium text-navy-500 uppercase mb-1">Commitment 1</p>
                    <p className="text-navy-200">{c.commitment_1.description}</p>
                  </div>
                  <div>
                    <p className="text-xs font-medium text-navy-500 uppercase mb-1">Commitment 2</p>
                    <p className="text-navy-200">{c.commitment_2.description}</p>
                  </div>
                </div>
                <div className="text-sm text-red-300">
                  Type: {c.type} | Severity: {c.severity}
                </div>
                <p className="text-navy-400 text-sm mt-1">{c.explanation}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Completed After Deadline */}
      {changes.completed_after_deadline && changes.completed_after_deadline.length > 0 && (
        <section className="card mb-6">
          <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
            <Clock className="w-5 h-5 text-orange-400" /> Completed After Deadline
          </h3>
          <div className="space-y-3">
            {changes.completed_after_deadline.map((c: any, i: number) => (
              <div key={i} className="p-4 rounded-lg bg-orange-900/20 border border-orange-800">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-navy-200 font-medium mb-1">{c.description}</p>
                    <div className="flex items-center gap-4 text-sm text-navy-400">
                      <span>Deadline: {new Date(c.deadline).toLocaleDateString()}</span>
                      <span>Completed: {new Date(c.completed_at).toLocaleDateString()}</span>
                      <span className="text-orange-400 font-medium">{c.days_late} days late</span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Empty state */}
      {Object.values(changes).every((arr: any) => !arr || arr.length === 0) && (
        <div className="card text-center py-16">
          <div className="w-24 h-24 rounded-full bg-green-900/20 flex items-center justify-center mx-auto mb-6 text-green-400">
            <CheckCircle className="w-10 h-10" />
          </div>
          <h3 className="text-lg font-medium text-navy-300 mb-2">No commitment changes detected</h3>
          <p className="text-navy-500 text-sm">
            All commitments appear consistent across your meetings.
          </p>
        </div>
      )}
    </div>
  )
}

function StatCard({ label, value, icon: Icon, color }: any) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between">
        <div className={`p-2 rounded-lg bg-navy-800/50 ${color}`}><Icon className="w-5 h-5" /></div>
        <div className="text-right">
          <p className="text-xs font-medium text-navy-400 uppercase">{label}</p>
          <p className="text-2xl font-bold text-navy-50">{value}</p>
        </div>
      </div>
    </div>
  )
}

function CheckCircle({ className }: any) {
  return <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>
}