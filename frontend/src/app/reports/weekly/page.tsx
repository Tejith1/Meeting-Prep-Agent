"use client"

import { useEffect, useState } from "react"
import { Calendar, RefreshCw, FileText, Download, TrendingUp, AlertCircle, Clock, Brain } from "lucide-react"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"

export default function WeeklyReportsPage() {
  const [reports, setReports] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [selectedReport, setSelectedReport] = useState<any>(null)

  useEffect(() => {
    loadReports()
  }, [])

  const loadReports = async () => {
    setLoading(true)
    try {
      const res = await api.listWeeklyReports(20)
      if (res.ok) {
        setReports(await res.json())
      }
    } catch (e) {
      console.error("Failed to load reports", e)
    } finally {
      setLoading(false)
    }
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const res = await api.autoGenerateWeeklyReport()
      if (res.ok) {
        const report = await res.json()
        setReports([report, ...reports])
        setSelectedReport(report)
      } else {
        alert("Failed to generate report")
      }
    } catch (e) {
      alert("Failed to generate report")
    } finally {
      setGenerating(false)
    }
  }

  const handleDownload = (report: any) => {
    const content = `WEEKLY MEETING INTELLIGENCE REPORT
Period: ${new Date(report.period_start).toLocaleDateString()} - ${new Date(report.period_end).toLocaleDateString()}
Generated: ${new Date(report.created_at).toLocaleDateString()}

${report.report_content.summary || ""}

METRICS:
- Total Meetings: ${report.report_content.metrics?.total_meetings || 0}
- Completed Meetings: ${report.report_content.metrics?.completed_meetings || 0}
- New Commitments: ${report.report_content.metrics?.new_commitments || 0}
- Completed Commitments: ${report.report_content.metrics?.completed_commitments || 0}
- Overdue Commitments: ${report.report_content.metrics?.overdue_commitments || 0}
- Total Action Items: ${report.report_content.metrics?.total_action_items || 0}
- Completed Actions: ${report.report_content.metrics?.completed_actions || 0}
- Pending Actions: ${report.report_content.metrics?.pending_actions || 0}
- Overdue Actions: ${report.report_content.metrics?.overdue_actions || 0}

IMPORTANT DECISIONS:
${report.report_content.important_decisions?.map((d: any) => `- ${d.decision} (from ${d.meeting_title})`).join("\n") || "None"}

UNRESOLVED TOPICS:
${report.report_content.unresolved_topics?.map((u: any) => `- ${u.question} (from ${u.meeting_title})`).join("\n") || "None"}

UPCOMING PRIORITIES:
${report.report_content.upcoming_priorities?.map((p: any) => `- ${p.description} (due: ${p.deadline})`).join("\n") || "None"}

FREQUENT TOPICS:
${report.report_content.frequent_topics?.map((t: any) => `- ${t.topic} (${t.count})`).join("\n") || "None"}
`
    const blob = new Blob([content], { type: "text/plain" })
    const url = URL.createObjectURL(blob)
    const a = document.createElement("a")
    a.href = url
    a.download = `weekly-report-${report.period_start}-${report.period_end}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-50 flex items-center gap-2">
            <FileText className="w-6 h-6" /> Weekly Intelligence Reports
          </h2>
          <p className="text-navy-400 text-sm mt-1">Weekly summaries of meeting activity, commitments, and priorities</p>
        </div>
        <Button
          onClick={handleGenerate}
          disabled={generating}
          className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3"
        >
          {generating ? (
            <><RefreshCw className="mr-2 w-4 h-4 animate-spin" />Generating...</>
          ) : (
            <><Brain className="mr-2 w-4 h-4" />Generate This Week's Report</>
          )}
        </Button>
      </div>

      {selectedReport && (
        <div className="card mb-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-navy-300">Report Details</h3>
            <Button variant="outline" onClick={() => setSelectedReport(null)}>
              Close
            </Button>
          </div>
          <ReportDetail report={selectedReport} onDownload={handleDownload} />
        </div>
      )}

      {reports.length === 0 && !loading ? (
        <div className="card text-center py-16">
          <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-navy-600">
            <FileText className="w-10 h-10" />
          </div>
          <h3 className="text-lg font-medium text-navy-300 mb-2">No weekly reports yet</h3>
          <p className="text-navy-500 text-sm mb-6">
            Generate your first weekly intelligence report to see meeting insights.
          </p>
          <Button
            onClick={handleGenerate}
            disabled={generating}
            className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3"
          >
            <Brain className="mr-2 w-4 h-4" /> Generate Report
          </Button>
        </div>
      ) : (
        <div className="card">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-navy-800 text-navy-400 text-xs uppercase tracking-wider">
                  <th className="pb-3 font-medium">Period</th>
                  <th className="pb-3 font-medium">Meetings</th>
                  <th className="pb-3 font-medium">New Commitments</th>
                  <th className="pb-3 font-medium">Completed</th>
                  <th className="pb-3 font-medium">Overdue</th>
                  <th className="pb-3 font-medium">Status</th>
                  <th className="pb-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r: any) => (
                  <tr key={r.id} className="border-b border-navy-800 hover:bg-navy-900/50 transition-colors">
                    <td className="py-3">
                      <span className="text-navy-200 font-medium">
                        {new Date(r.period_start).toLocaleDateString()} - {new Date(r.period_end).toLocaleDateString()}
                      </span>
                      <p className="text-navy-500 text-xs">Generated {new Date(r.created_at).toLocaleDateString()}</p>
                    </td>
                    <td className="py-3 text-navy-400">{r.report_content.metrics?.total_meetings || 0}</td>
                    <td className="py-3 text-navy-400">{r.report_content.metrics?.new_commitments || 0}</td>
                    <td className="py-3 text-green-400">{r.report_content.metrics?.completed_commitments || 0}</td>
                    <td className="py-3">
                      <span className={`inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${
                        (r.report_content.metrics?.overdue_commitments || 0) > 0
                          ? "bg-red-900/30 text-red-400"
                          : "bg-navy-800 text-navy-300"
                      }`}>
                        {r.report_content.metrics?.overdue_commitments || 0}
                      </span>
                    </td>
                    <td className="py-3">
                      <span className={`inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${
                        r.status === "generated" ? "bg-green-900/30 text-green-400" :
                        r.status === "pending" ? "bg-amber-900/30 text-amber-400" :
                        "bg-navy-800 text-navy-300"
                      }`}>
                        {r.status}
                      </span>
                    </td>
                    <td className="py-3 text-right">
                      <Button variant="ghost" size="sm" onClick={() => setSelectedReport(r)}>
                        <FileText className="w-4 h-4" /> View
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => handleDownload(r)}>
                        <Download className="w-4 h-4" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

function ReportDetail({ report, onDownload }: any) {
  const c = report.report_content

  return (
    <div className="space-y-6">
      <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
        <div className="grid md:grid-cols-4 gap-4 mb-4">
          <div>
            <p className="text-xs font-medium text-navy-400 uppercase mb-1">Period</p>
            <p className="text-navy-200">{new Date(report.period_start).toLocaleDateString()} - {new Date(report.period_end).toLocaleDateString()}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-navy-400 uppercase mb-1">Generated</p>
            <p className="text-navy-200">{new Date(report.created_at).toLocaleDateString()}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-navy-400 uppercase mb-1">Status</p>
            <p className="text-navy-200">{report.status}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-navy-400 uppercase mb-1">Meetings</p>
            <p className="text-navy-200">{c.metrics?.total_meetings || 0}</p>
          </div>
        </div>
      </div>

      {c.summary && (
        <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
          <h4 className="text-sm font-medium text-navy-300 mb-2">Summary</h4>
          <p className="text-navy-200 whitespace-pre-line">{c.summary}</p>
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-4">
        {c.important_decisions && c.important_decisions.length > 0 && (
          <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
            <h4 className="text-sm font-medium text-navy-300 mb-2 flex items-center gap-2">
              <Brain className="w-4 h-4" /> Important Decisions
            </h4>
            <ul className="space-y-1 text-sm">
              {c.important_decisions.slice(0, 5).map((d: any, i: number) => (
                <li key={i} className="text-navy-200 border-l-2 border-navy-600 pl-3">
                  {d.decision} <span className="text-navy-500">({d.meeting_title})</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {c.unresolved_topics && c.unresolved_topics.length > 0 && (
          <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
            <h4 className="text-sm font-medium text-navy-300 mb-2 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-amber-400" /> Unresolved Topics
            </h4>
            <ul className="space-y-1 text-sm">
              {c.unresolved_topics.slice(0, 5).map((u: any, i: number) => (
                <li key={i} className="text-navy-200 border-l-2 border-amber-600 pl-3">
                  {u.question} <span className="text-navy-500">({u.meeting_title})</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {c.upcoming_priorities && c.upcoming_priorities.length > 0 && (
          <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
            <h4 className="text-sm font-medium text-navy-300 mb-2 flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-emerald-400" /> Upcoming Priorities
            </h4>
            <ul className="space-y-1 text-sm">
              {c.upcoming_priorities.slice(0, 5).map((p: any, i: number) => (
                <li key={i} className="text-navy-200 border-l-2 border-emerald-600 pl-3">
                  {p.description} <span className="text-navy-500">(due: {p.deadline ? new Date(p.deadline).toLocaleDateString() : "soon"})</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {c.frequent_topics && c.frequent_topics.length > 0 && (
          <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
            <h4 className="text-sm font-medium text-navy-300 mb-2">Frequent Topics</h4>
            <div className="flex flex-wrap gap-2">
              {c.frequent_topics.map((t: any, i: number) => (
                <span key={i} className="px-2 py-1 rounded bg-navy-800 border border-navy-700 text-xs text-navy-300">
                  {t.topic} ({t.count})
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="flex gap-3">
        <Button onClick={() => onDownload(report)} variant="outline">
          <Download className="mr-2 w-4 h-4" /> Download Report
        </Button>
      </div>
    </div>
  )
}