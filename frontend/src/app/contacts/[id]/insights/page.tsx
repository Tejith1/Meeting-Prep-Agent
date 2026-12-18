"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import {
  Brain, TrendingUp, TrendingDown, Clock, AlertCircle,
  CheckCircle, XCircle, Users, Target, FileText
} from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function ContactInsightsPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [contact, setContact] = useState<any>(null)
  const [insights, setInsights] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn && id) {
      loadData()
    }
  }, [isLoggedIn, authLoading, id, router])

  const loadData = async () => {
    setLoading(true)
    try {
      const [cRes, iRes] = await Promise.all([
        api.getContact(id),
        api.getContactInsights(id),
      ])
      setContact(await cRes.json())
      setInsights(await iRes.json())
    } catch (e) {
      alert("Failed to load insights")
    } finally {
      setLoading(false)
    }
  }

  if (loading || authLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  if (!contact) {
    return <div className="text-center py-20 text-navy-400">Contact not found.</div>
  }

  if (!insights) {
    return <div className="text-center py-20 text-navy-400">Failed to load insights.</div>
  }

  return (
    <div className="max-w-6xl mx-auto py-8 space-y-6">
      <div className="flex items-center justify-between">
        <Button asChild variant="outline">
          <Link href={`/contacts/${id}`}>
            Back to contact
          </Link>
        </Button>
      </div>

      <div className="card">
        <div className="mb-6">
          <div className="flex items-center gap-4 mb-4">
            <div className="w-12 h-12 rounded-full bg-navy-700 flex items-center justify-center text-navy-50 font-semibold">
              {contact.full_name.charAt(0).toUpperCase()}
            </div>
            <div>
              <h2 className="text-2xl font-bold text-navy-50">{contact.full_name}</h2>
              <p className="text-navy-400 text-sm">{contact.company || "No company"}</p>
            </div>
          </div>
          <h3 className="text-lg font-semibold text-navy-300">Relationship Intelligence Dashboard</h3>
        </div>

        {/* Key Metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <MetricCard
            label="Total Meetings"
            value={insights.total_meetings}
            icon={Users}
            color="text-blue-400"
          />
          <MetricCard
            label="Pending Commitments"
            value={insights.pending_commitments}
            icon={AlertCircle}
            color="text-amber-400"
          />
          <MetricCard
            label="Overdue Commitments"
            value={insights.overdue_commitments}
            icon={XCircle}
            color="text-red-400"
          />
          <MetricCard
            label="Completion Rate"
            value={`${Math.round((insights.commitment_completion_rate || 0) * 100)}%`}
            icon={CheckCircle}
            color="text-green-400"
          />
        </div>

        {/* Additional Metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <MetricCard
            label="Interaction Frequency"
            value={insights.interaction_frequency || "N/A"}
            icon={Clock}
            color="text-purple-400"
          />
          <MetricCard
            label="Avg Follow-up Time"
            value={`${insights.avg_followup_time || "N/A"} days`}
            icon={TrendingUp}
            color="text-cyan-400"
          />
          <MetricCard
            label="Repeated Topics"
            value={insights.repeated_topics?.length || 0}
            icon={Target}
            color="text-pink-400"
          />
          <MetricCard
            label="Unresolved Topics"
            value={insights.unresolved_topics?.length || 0}
            icon={FileText}
            color="text-orange-400"
          />
        </div>

        {/* AI Insights */}
        {insights.ai_insights && insights.ai_insights.length > 0 && (
          <section className="mb-8">
            <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
              <Brain className="w-5 h-5 text-amber-400" /> AI Insights
            </h3>
            <div className="space-y-3">
              {insights.ai_insights.map((insight: any, i: number) => (
                <div
                  key={i}
                  className={`p-4 rounded-lg border ${
                    insight.priority === "high"
                      ? "bg-red-900/20 border-red-800"
                      : insight.priority === "medium"
                      ? "bg-amber-900/20 border-amber-800"
                      : "bg-blue-900/20 border-blue-800"
                  }`}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <span className="text-sm font-medium text-navy-200 capitalize">{insight.type}</span>
                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                          insight.priority === "high"
                            ? "bg-red-900/30 text-red-400"
                            : insight.priority === "medium"
                            ? "bg-amber-900/30 text-amber-400"
                            : "bg-blue-900/30 text-blue-400"
                        }`}>
                          {insight.priority}
                        </span>
                      </div>
                      <h4 className="text-navy-200 font-medium mb-1">{insight.title}</h4>
                      <p className="text-navy-400 text-sm">{insight.description}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Repeated Topics */}
        {insights.repeated_topics && insights.repeated_topics.length > 0 && (
          <section className="mb-8">
            <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
              <Target className="w-5 h-5 text-pink-400" /> Repeated Discussion Topics
            </h3>
            <div className="flex flex-wrap gap-2">
              {insights.repeated_topics.slice(0, 10).map((topic: any, i: number) => (
                <span
                  key={i}
                  className="px-3 py-1.5 rounded-lg bg-navy-800 border border-navy-700 text-sm text-navy-300"
                >
                  {topic.topic} <span className="text-navy-500">({topic.count})</span>
                </span>
              ))}
            </div>
          </section>
        )}

        {/* Topic Frequency */}
        {insights.topic_frequency && insights.topic_frequency.length > 0 && (
          <section className="mb-8">
            <h3 className="text-lg font-semibold text-navy-300 mb-4">Topic Frequency</h3>
            <div className="space-y-2">
              {insights.topic_frequency.slice(0, 10).map((topic: any, i: number) => (
                <div
                  key={i}
                  className="flex items-center justify-between p-3 rounded-lg bg-navy-900 border border-navy-800"
                >
                  <span className="text-navy-200">{topic.topic}</span>
                  <span className="text-navy-500 text-sm">{topic.count} mentions</span>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Timeline Charts */}
        <div className="grid md:grid-cols-2 gap-6">
          {/* Meeting Activity Timeline */}
          {insights.meeting_activity_timeline && (
            <section>
              <h3 className="text-lg font-semibold text-navy-300 mb-4">Meeting Activity</h3>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {insights.meeting_activity_timeline.slice(0, 10).map((m: any, i: number) => (
                  <div key={i} className="p-3 rounded-lg bg-navy-900 border border-navy-800">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium text-navy-200">{m.title}</span>
                      <span className="text-xs text-navy-500">{m.date ? new Date(m.date).toLocaleDateString() : "TBD"}</span>
                    </div>
                    <div className="flex items-center gap-3 mt-1 text-xs text-navy-500">
                      <span className={`px-2 py-0.5 rounded ${
                        m.has_summary ? "bg-green-900/30 text-green-400" : "bg-amber-900/30 text-amber-400"
                      }`}>
                        {m.has_summary ? "Summarized" : "Pending"}
                      </span>
                      <span>{m.status}</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Commitment Trend */}
          {insights.commitment_trend && (
            <section>
              <h3 className="text-lg font-semibold text-navy-300 mb-4">Commitment Trend (Last 12 Months)</h3>
              <div className="space-y-3">
                {insights.commitment_trend.months.map((month: string, i: number) => (
                  <div key={i} className="p-3 rounded-lg bg-navy-900 border border-navy-800">
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium text-navy-200">{month}</span>
                    </div>
                    <div className="flex gap-4 text-sm">
                      <span className="text-green-400">Created: {insights.commitment_trend.created[i]}</span>
                      <span className="text-blue-400">Completed: {insights.commitment_trend.completed[i]}</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Action Item Status */}
          {insights.action_item_status && Object.keys(insights.action_item_status).length > 0 && (
            <section>
              <h3 className="text-lg font-semibold text-navy-300 mb-4">Action Item Status</h3>
              <div className="flex flex-wrap gap-3">
                {Object.entries(insights.action_item_status).map(([status, count]) => (
                  <span
                    key={status}
                    className={`px-3 py-1 rounded-lg text-sm font-medium ${
                      status === "completed" ? "bg-green-900/30 text-green-400" :
                      status === "overdue" ? "bg-red-900/30 text-red-400" :
                      status === "in_progress" ? "bg-blue-900/30 text-blue-400" :
                      "bg-navy-800 text-navy-300"
                    }`}
                  >
                    {status}: {String(count)}
                  </span>
                ))}
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  )
}

function MetricCard({ label, value, icon: Icon, color }: any) {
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