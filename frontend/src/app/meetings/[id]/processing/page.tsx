"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import {
  RefreshCw, CheckCircle, AlertCircle, Clock, FileText,
  Brain, Mail, ListTodo, ChevronRight, AlertTriangle
} from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

const STAGE_CONFIG = {
  transcript: { label: "Transcript", icon: FileText, color: "text-blue-400" },
  participants: { label: "Participants", icon: Brain, color: "text-purple-400" },
  analysis: { label: "Analysis", icon: Brain, color: "text-indigo-400" },
  decisions: { label: "Decisions", icon: CheckCircle, color: "text-green-400" },
  commitments: { label: "Commitments", icon: Brain, color: "text-amber-400" },
  action_items: { label: "Action Items", icon: ListTodo, color: "text-orange-400" },
  comparison: { label: "History Comparison", icon: ChevronRight, color: "text-cyan-400" },
  memory: { label: "Memory Update", icon: Brain, color: "text-pink-400" },
  followup: { label: "Follow-up Draft", icon: Mail, color: "text-emerald-400" },
}

export default function MeetingProcessingPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState<"idle" | "processing" | "completed" | "failed">("idle")

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn && id) {
      // Check for existing processing status
      api.getProcessingStatus(id).then(res => {
        if (res.ok) res.json().then(data => {
          if (data.status === "awaiting_review" || data.status === "completed") {
            setResult({ overall_status: data.status, stages: {} })
            setStatus("completed")
          }
        })
      })
    }
  }, [isLoggedIn, authLoading, id, router])

  const startProcessing = async () => {
    setLoading(true)
    setStatus("processing")
    try {
      const res = await api.processMeeting(id)
      if (!res.ok) throw new Error("Processing failed")
      const data = await res.json()
      setResult(data)
      setStatus(data.overall_status === "awaiting_review" ? "completed" : "failed")
    } catch (e: any) {
      setStatus("failed")
      alert(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    // Check for existing processing status
    api.getProcessingStatus(id).then(res => {
      if (res.ok) res.json().then(data => {
        if (data.status === "awaiting_review" || data.status === "completed") {
          setResult({ overall_status: data.status, stages: {} })
          setStatus("completed")
        }
      })
    })
  }, [id])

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
          <h2 className="text-xl font-bold text-navy-50">Post-Meeting Processing</h2>
          <p className="text-navy-400 text-sm mt-1">
            Run the full pipeline: transcript analysis → decision extraction → commitment tracking → follow-up generation
          </p>
        </div>

        <div className="mb-6 flex items-center gap-4">
          <div className={`flex items-center gap-2 px-3 py-1 rounded-full ${
            status === "processing" ? "bg-amber-900/30 text-amber-400" :
            status === "completed" ? "bg-green-900/30 text-green-400" :
            status === "failed" ? "bg-red-900/30 text-red-400" :
            "bg-navy-800 text-navy-300"
          }`}>
            {status === "processing" && <Clock className="w-4 h-4 animate-spin" />}
            {status === "completed" && <CheckCircle className="w-4 h-4" />}
            {status === "failed" && <AlertCircle className="w-4 h-4" />}
            <span className="text-sm font-medium capitalize">{status}</span>
          </div>

          {status === "idle" && (
            <Button
              onClick={startProcessing}
              disabled={loading}
              className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3"
            >
              {loading ? (
                <><RefreshCw className="mr-2 w-4 h-4 animate-spin" />Processing...</>
              ) : (
                <><Brain className="mr-2 w-4 h-4" />Start Processing</>
              )}
            </Button>
          )}

          {status === "completed" && (
            <Button asChild variant="outline" className="px-4">
              <Link href={`/meetings/${id}/review`}>
                Review Results
              </Link>
            </Button>
          )}
        </div>

        {result && (
          <div className="space-y-4">
            <h3 className="text-lg font-semibold text-navy-300">Pipeline Stages</h3>
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {Object.entries(STAGE_CONFIG).map(([key, config]) => {
                const stageData = result.stages?.[key]
                const Icon = config.icon
                const completed = stageData !== undefined
                const hasError = stageData?.error

                return (
                  <div
                    key={key}
                    className={`p-4 rounded-lg border transition-colors ${
                      completed
                        ? hasError
                          ? "bg-red-900/20 border-red-800"
                          : "bg-green-900/20 border-green-800"
                        : "bg-navy-900 border-navy-800"
                    }`}
                  >
                    <div className="flex items-center gap-3 mb-2">
                      <div className={`p-2 rounded-lg ${config.color} bg-navy-800/50`}>
                        <Icon className="w-4 h-4" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-navy-200">{config.label}</p>
                        <p className="text-xs text-navy-500">
                          {completed ? (hasError ? "Error" : "Completed") : "Pending"}
                        </p>
                      </div>
                    </div>
                    {stageData && (
                      <div className="text-xs text-navy-400 space-y-1">
                        {stageData.count !== undefined && (
                          <span>Count: {stageData.count}</span>
                        )}
                        {stageData.new !== undefined && (
                          <span>New: {stageData.new}</span>
                        )}
                        {stageData.updated !== undefined && (
                          <span>Updated: {stageData.updated}</span>
                        )}
                        {stageData.error && (
                          <span className="text-red-400">Error: {stageData.error}</span>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {!result && status === "idle" && (
          <div className="text-center py-12">
            <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-navy-600">
              <Brain className="w-10 h-10" />
            </div>
            <h3 className="text-lg font-medium text-navy-300 mb-2">Ready to process</h3>
            <p className="text-navy-500 text-sm mb-6">
              This will analyze the meeting transcript and extract decisions, commitments, and action items.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}