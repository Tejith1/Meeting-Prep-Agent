"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import {
  CheckCircle, XCircle, Edit2, AlertCircle, FileText,
  Brain, Mail, ListTodo, ChevronRight, AlertTriangle,
  Download, MessageSquare
} from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function MeetingReviewPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [meeting, setMeeting] = useState<any>(null)
  const [summary, setSummary] = useState<any>(null)
  const [decisions, setDecisions] = useState<any[]>([])
  const [commitments, setCommitments] = useState<any[]>([])
  const [actionItems, setActionItems] = useState<any[]>([])
  const [followup, setFollowup] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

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
      const [mRes, sRes, dRes, cRes, aiRes, fRes] = await Promise.all([
        api.getMeeting(id),
        api.getSummary(id).catch(() => null),
        api.getDecisions(id).catch(() => null),
        api.getCommitments({ meeting_id: id }).catch(() => null),
        api.getActionItems(id).catch(() => null),
        api.getFollowups(id).catch(() => null),
      ])
      setMeeting(await mRes.json())
      if (sRes && sRes.ok) setSummary(await sRes.json())
      if (dRes && dRes.ok) setDecisions(await dRes.json())
      if (cRes && cRes.ok) setCommitments(await cRes.json())
      if (aiRes && aiRes.ok) setActionItems(await aiRes.json())
      if (fRes && fRes.ok) {
        const followups = await fRes.json()
        if (followups.length > 0) setFollowup(followups[0])
      }
    } catch (e) {
      alert("Failed to load review data")
    } finally {
      setLoading(false)
    }
  }

  const handleApproveDecision = async (decisionId: string, action: "approve" | "reject") => {
    try {
      await api.reviewDecision(decisionId, { review_status: action === "approve" ? "approved" : "rejected" })
      setDecisions(decisions.map(d => d.id === decisionId ? { ...d, review_status: action === "approve" ? "approved" : "rejected" } : d))
    } catch (e) {
      alert("Failed to update decision")
    }
  }

  const handleApproveCommitment = async (commitmentId: string, action: "approve" | "reject") => {
    // Would update commitment status
  }

  const handleApproveFollowup = async () => {
    if (!followup) return
    try {
      setSaving(true)
      await api.approveFollowup(followup.id)
      setFollowup({ ...followup, status: "approved" })
    } catch (e) {
      alert("Failed to approve follow-up")
    } finally {
      setSaving(false)
    }
  }

  const handleDownloadFollowup = () => {
    if (!followup) return
    const content = `Subject: ${followup.subject}\n\n${followup.body}`
    const blob = new Blob([content], { type: "text/plain" })
    const url = URL.createObjectURL(blob)
    const a = document.createElement("a")
    a.href = url
    a.download = `followup-${followup.id}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading || authLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  if (!meeting) {
    return <div className="text-center py-20 text-navy-400">Meeting not found.</div>
  }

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
          <h2 className="text-xl font-bold text-navy-50">Post-Meeting Review</h2>
          <p className="text-navy-400 text-sm mt-1">Review and approve extracted information before it becomes confirmed memory</p>
        </div>

        <div className="mb-6 p-4 rounded-lg bg-navy-900 border border-navy-800">
          <h3 className="text-lg font-semibold text-navy-200 mb-2">{meeting.title}</h3>
          <p className="text-navy-400 text-sm">{meeting.description || "No description"}</p>
        </div>

        {/* Decisions */}
        <section className="mb-8">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-navy-300 flex items-center gap-2">
              <CheckCircle className="w-5 h-5 text-green-400" /> Decisions
            </h3>
            <span className="text-sm text-navy-500">{decisions.length} items</span>
          </div>

          {decisions.length === 0 ? (
            <div className="text-center py-8 text-navy-500">
              No decisions extracted
            </div>
          ) : (
            <div className="space-y-3">
              {decisions.map((d) => (
                <DecisionCard
                  key={d.id}
                  decision={d}
                  onApprove={() => handleApproveDecision(d.id, "approve")}
                  onReject={() => handleApproveDecision(d.id, "reject")}
                />
              ))}
            </div>
          )}
        </section>

        {/* Commitments */}
        <section className="mb-8">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-navy-300 flex items-center gap-2">
              <Brain className="w-5 h-5 text-amber-400" /> Commitments
            </h3>
            <span className="text-sm text-navy-500">{commitments.length} items</span>
          </div>

          {commitments.length === 0 ? (
            <div className="text-center py-8 text-navy-500">
              No commitments extracted
            </div>
          ) : (
            <div className="space-y-3">
              {commitments.map((c) => (
                <CommitmentCard
                  key={c.id}
                  commitment={c}
                />
              ))}
            </div>
          )}
        </section>

        {/* Action Items */}
        <section className="mb-8">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-navy-300 flex items-center gap-2">
              <ListTodo className="w-5 h-5 text-orange-400" /> Action Items
            </h3>
            <span className="text-sm text-navy-500">{actionItems.length} items</span>
          </div>

          {actionItems.length === 0 ? (
            <div className="text-center py-8 text-navy-500">
              No action items extracted
            </div>
          ) : (
            <div className="space-y-3">
              {actionItems.map((ai) => (
                <ActionItemCard
                  key={ai.id}
                  actionItem={ai}
                />
              ))}
            </div>
          )}
        </section>

        {/* Follow-up Draft */}
        <section className="mb-8">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-navy-300 flex items-center gap-2">
              <Mail className="w-5 h-5 text-emerald-400" /> Follow-up Draft
            </h3>
          </div>

          {followup ? (
            <FollowupCard
              followup={followup}
              onApprove={handleApproveFollowup}
              onDownload={handleDownloadFollowup}
              saving={saving}
            />
          ) : (
            <div className="text-center py-8 text-navy-500">
              No follow-up draft generated
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

function DecisionCard({ decision, onApprove, onReject }: any) {
  return (
    <div className={`p-4 rounded-lg border transition-colors ${
      decision.review_status === "approved"
        ? "bg-green-900/20 border-green-800"
        : decision.review_status === "rejected"
        ? "bg-red-900/20 border-red-800"
        : "bg-navy-900 border-navy-800"
    }`}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <p className="text-navy-200 mb-2">{decision.description}</p>
          <div className="flex items-center gap-3 text-xs text-navy-500">
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${
              decision.review_status === "approved"
                ? "bg-green-900/30 text-green-400"
                : decision.review_status === "rejected"
                ? "bg-red-900/30 text-red-400"
                : "bg-amber-900/30 text-amber-400"
            }`}>
              {decision.review_status || "pending"}
            </span>
            <span>Confidence: {Math.round((decision.confidence || 0.5) * 100)}%</span>
            {decision.source_reference && (
              <span className="truncate max-w-xs" title={decision.source_reference}>
                Source: {decision.source_reference}
              </span>
            )}
          </div>
        </div>
        {decision.review_status === "pending" && (
          <div className="flex gap-2 shrink-0">
            <Button size="sm" onClick={onApprove} className="bg-green-600 hover:bg-green-700">
              <CheckCircle className="w-4 h-4" />
            </Button>
            <Button size="sm" variant="outline" onClick={onReject} className="border-red-600 text-red-400 hover:bg-red-600/10">
              <XCircle className="w-4 h-4" />
            </Button>
          </div>
        )}
      </div>
    </div>
  )
}

function CommitmentCard({ commitment }: any) {
  return (
    <div className={`p-4 rounded-lg border transition-colors ${
      commitment.status === "active"
        ? "bg-amber-900/20 border-amber-800"
        : commitment.status === "completed"
        ? "bg-green-900/20 border-green-800"
        : "bg-navy-900 border-navy-800"
    }`}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <p className="text-navy-200 mb-2">{commitment.description}</p>
          <div className="flex flex-wrap items-center gap-3 text-xs text-navy-500">
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${
              commitment.status === "active"
                ? "bg-amber-900/30 text-amber-400"
                : commitment.status === "completed"
                ? "bg-green-900/30 text-green-400"
                : "bg-navy-800 text-navy-400"
            }`}>
              {commitment.status}
            </span>
            {commitment.deadline && (
              <span>Deadline: {new Date(commitment.deadline).toLocaleDateString()}</span>
            )}
            <span>Confidence: {Math.round((commitment.confidence || 0.5) * 100)}%</span>
          </div>
        </div>
      </div>
    </div>
  )
}

function ActionItemCard({ actionItem }: any) {
  return (
    <div className={`p-4 rounded-lg border transition-colors ${
      actionItem.status === "completed"
        ? "bg-green-900/20 border-green-800"
        : actionItem.status === "overdue"
        ? "bg-red-900/20 border-red-800"
        : "bg-navy-900 border-navy-800"
    }`}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <p className="text-navy-200 mb-2">{actionItem.description}</p>
          <div className="flex flex-wrap items-center gap-3 text-xs text-navy-500">
            {actionItem.category && (
              <span className="px-2 py-0.5 rounded bg-indigo-900/30 text-indigo-300 text-xs font-medium capitalize">
                {actionItem.category.replace("_", " ")}
              </span>
            )}
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${
              actionItem.status === "completed"
                ? "bg-green-900/30 text-green-400"
                : actionItem.is_overdue || actionItem.status === "overdue"
                ? "bg-red-900/30 text-red-400"
                : actionItem.status === "in_progress"
                ? "bg-blue-900/30 text-blue-400"
                : "bg-navy-800 text-navy-400"
            }`}>
              {actionItem.status}
            </span>
            {actionItem.owner_name && (
              <span className="text-navy-300">Owner: {actionItem.owner_name}</span>
            )}
            {actionItem.deadline && (
              <span>Due: {new Date(actionItem.deadline).toLocaleDateString()}</span>
            )}
            <span>Priority: P{actionItem.priority}</span>
            <span>Progress: {actionItem.progress_percent ?? 0}%</span>
          </div>
        </div>
      </div>
    </div>
  )
}

function FollowupCard({ followup, onApprove, onDownload, saving }: any) {
  return (
    <div className={`p-4 rounded-lg border transition-colors ${
      followup.status === "approved"
        ? "bg-green-900/20 border-green-800"
        : followup.status === "draft"
        ? "bg-amber-900/20 border-amber-800"
        : "bg-navy-900 border-navy-800"
    }`}>
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-navy-400 mb-1">Subject</p>
            <p className="text-navy-200">{followup.subject || "No subject"}</p>
          </div>
          {followup.status === "draft" && (
            <div className="flex gap-2">
              <Button onClick={onApprove} disabled={saving} className="bg-green-600 hover:bg-green-700">
                <CheckCircle className="mr-2 w-4 h-4" />
                {saving ? "Approving..." : "Approve & Send"}
              </Button>
              <Button variant="outline" onClick={onDownload}>
                <Download className="mr-2 w-4 h-4" /> Download
              </Button>
            </div>
          )}
        </div>
        <div>
          <p className="text-sm font-medium text-navy-400 mb-1">Body</p>
          <div className="rounded-lg bg-navy-950 p-4 text-navy-200 whitespace-pre-wrap font-mono text-sm max-h-64 overflow-y-auto">
            {followup.body || "No body"}
          </div>
        </div>
        <div className="flex items-center gap-3 text-xs text-navy-500">
          <span className={`px-2 py-0.5 rounded text-xs font-medium ${
            followup.status === "approved"
              ? "bg-green-900/30 text-green-400"
              : followup.status === "sent"
              ? "bg-blue-900/30 text-blue-400"
              : "bg-amber-900/30 text-amber-400"
          }`}>
            {followup.status}
          </span>
        </div>
      </div>
    </div>
  )
}