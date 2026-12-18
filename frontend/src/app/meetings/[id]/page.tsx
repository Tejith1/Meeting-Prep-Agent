"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import { FileText, Brain, Upload, ArrowLeft, Clock, CheckCircle, ExternalLink, Copy, Link as LinkIcon } from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function MeetingDetailPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [meeting, setMeeting] = useState<any>(null)
  const [summary, setSummary] = useState<any>(null)
  const [transcriptText, setTranscriptText] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn && id) {
      loadMeetingData()
    }
  }, [isLoggedIn, authLoading, id, router])

  async function loadMeetingData() {
    setLoading(true)
    try {
      const [mRes, sRes] = await Promise.all([
        api.getMeeting(id),
        api.getSummary(id).catch(() => null),
      ])
      if (!mRes.ok) {
        if (mRes.status === 404) {
          setMeeting(null)
          return
        }
        const err = await mRes.json().catch(() => ({}))
        throw new Error(err.detail || "Failed to load meeting data")
      }
      setMeeting(await mRes.json())
      if (sRes && sRes.ok) {
        setSummary(await sRes.json())
      }
      // Load transcript text
      try {
        const tRes = await api.getTranscriptText(id)
        if (tRes.ok) {
          const data = await tRes.json()
          setTranscriptText(data.raw_text || null)
        }
      } catch {}
    } catch {
      alert("Failed to load meeting data")
    } finally {
      setLoading(false)
    }
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    const form = new FormData()
    form.append("file", file)
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/meetings/${id}/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
        body: form,
      })
      if (!res.ok) {
        const err = await res.json()
        alert(err.detail || "Upload failed")
        return
      }
      loadMeetingData()
    } catch {
      alert("Upload failed")
    } finally {
      setUploading(false)
      e.target.value = ""
    }
  }

  async function handleGenerateSummary() {
    try {
      const res = await api.generateSummary(id)
      if (!res.ok) {
        const err = await res.json()
        alert(err.detail || "Summary generation failed")
        return
      }
      const data = await res.json()
      setSummary(data)
    } catch {
      alert("Summary generation failed")
    }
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
          <Link href="/meetings">
            <ArrowLeft className="mr-2 w-4 h-4" /> Back to meetings
          </Link>
        </Button>
      </div>

      {/* Meeting header */}
      <div className="card">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-navy-50">{meeting.title}</h1>
          <p className="text-navy-400 text-sm mt-1">{meeting.description || "No description"}</p>
        </div>

        <div className="grid md:grid-cols-3 gap-4 mb-6">
          <MetaBadge
            label="Date"
            value={new Date(meeting.meeting_date).toLocaleDateString(undefined, {
              month: "short",
              day: "numeric",
              year: "numeric",
            })}
          />
          <MetaBadge
            label="Time"
            value={
              new Date(meeting.meeting_date).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              }) + (meeting.duration_minutes ? ` (${meeting.duration_minutes} min)` : "")
            }
          />
          <MetaBadge
            label="Timezone"
            value={meeting.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "Local"}
          />
          <MetaBadge label="Type" value={meeting.meeting_type || "Not specified"} />
          <MetaBadge label="Status" value={meeting.status} />
          {meeting.platform && <MetaBadge label="Platform" value={meeting.platform} />}
        </div>

        {/* Meeting Link Section */}
        {meeting.meeting_url && (
          <div className="mb-4 p-3 rounded-lg bg-navy-900 border border-navy-800">
            <div className="flex items-center gap-2">
              <LinkIcon className="w-4 h-4 text-navy-400" />
              <span className="text-sm text-navy-400">Meeting Link</span>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <code className="text-sm text-accent-300 break-all">{meeting.meeting_url}</code>
              <button
                onClick={() => navigator.clipboard.writeText(meeting.meeting_url)}
                className="p-1 text-navy-400 hover:text-navy-200 transition-colors"
                title="Copy link"
              >
                <Copy className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {meeting.meeting_url && (
          <Button asChild className="bg-accent-600 hover:bg-accent-700 text-white">
            <a
              href={meeting.meeting_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              <ExternalLink className="mr-2 w-4 h-4" />
              Join Meeting
            </a>
          </Button>
        )}
      </div>

      {/* Transcript upload */}
      <section className="card">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
              <Upload className="w-4 h-4" /> Transcript
            </h2>
            <p className="text-navy-400 text-sm mt-1">Upload TXT, PDF, or DOCX (max 10MB)</p>
          </div>
          <div className="flex gap-2">
            {meeting.status === "completed" && meeting.transcript_id ? (
              <Button asChild variant="outline" disabled>
                <CheckCircle className="mr-2 w-4 h-4" /> Transcript uploaded
              </Button>
            ) : (
              <label className="flex items-center gap-2 px-3 py-2 rounded-lg border border-navy-600 bg-navy-800 text-navy-300 hover:bg-navy-700 transition-colors cursor-pointer">
                <Upload className="w-4 h-4" />
                <span>Upload transcript</span>
                <input type="file" accept=".txt,.pdf,.docx" className="hidden" onChange={handleUpload} />
              </label>
            )}
          </div>
        </div>

        {uploading && (
          <div className="flex items-center gap-3 py-4">
            <div className="h-3 w-24 rounded-full bg-navy-800 overflow-hidden">
              <div className="h-full bg-accent-500 animate-pulse" />
            </div>
            <span className="text-sm text-navy-400">Processing transcript...</span>
          </div>
        )}
      </section>

      {/* Summary */}
      {summary && (
        <section className="card">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
              <Brain className="w-4 h-4" /> AI Summary
            </h2>
            {meeting.status !== "completed" && (
              <Button onClick={handleGenerateSummary} disabled={uploading} className="px-4">
                Generate
              </Button>
            )}
          </div>

          <div className="space-y-5">
            {summary.overview && (
              <div>
                <p className="text-sm font-medium text-navy-400 uppercase mb-1">Overview</p>
                <p className="text-navy-200">{summary.overview}</p>
              </div>
            )}
            {summary.detailed_summary && (
              <div>
                <p className="text-sm font-medium text-navy-400 uppercase mb-1">Detailed Summary</p>
                <p className="text-navy-200 whitespace-pre-line">{summary.detailed_summary}</p>
              </div>
            )}
            {summary.topics?.length && (
              <div>
                <p className="text-sm font-medium text-navy-400 uppercase mb-2">Topics</p>
                <div className="flex flex-wrap gap-2">
                  {summary.topics.map((t: any, i: number) => (
                    <span key={i} className="px-3 py-1 rounded-lg bg-navy-800 border border-navy-700 text-sm text-navy-300">
                      {t.title}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {summary.decisions?.length && (
              <div>
                <p className="text-sm font-medium text-navy-400 uppercase mb-2">Decisions</p>
                <ul className="list-disc list-inside space-y-1 text-navy-200 text-sm">
                  {summary.decisions.map((d: string, i: number) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              </div>
            )}
            {summary.unresolved_questions?.length && (
              <div>
                <p className="text-sm font-medium text-navy-400 uppercase mb-2">Unresolved Questions</p>
                <ul className="list-disc list-inside space-y-1 text-navy-200 text-sm">
                  {summary.unresolved_questions.map((q: string, i: number) => (
                    <li key={i}>{q}</li>
                  ))}
                </ul>
              </div>
            )}
            {summary.key_takeaways?.length && (
              <div>
                <p className="text-sm font-medium text-navy-400 uppercase mb-2">Key Takeaways</p>
                <ul className="list-disc list-inside space-y-1 text-navy-200 text-sm">
                  {summary.key_takeaways.map((k: string, i: number) => (
                    <li key={i}>{k}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </section>
      )}

      {!summary && meeting.status === "completed" && (
        <div className="card py-8 text-center">
          <h3 className="text-lg font-medium text-navy-300 mb-2">No summary yet</h3>
          <p className="text-navy-500 text-sm mb-4">Upload a transcript to generate an AI summary.</p>
          <Button onClick={handleGenerateSummary} className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3">
            Generate Summary
          </Button>
        </div>
      )}

      {/* Transcript text preview */}
      {transcriptText && (
        <section className="card">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
              <FileText className="w-4 h-4" /> Transcript
            </h2>
          </div>
          <div className="rounded-lg border border-navy-800 bg-navy-950 p-4 max-h-96 overflow-y-auto text-sm text-navy-300 whitespace-pre-wrap font-mono">
            {transcriptText}
          </div>
        </section>
      )}
    </div>
  )
}

function MetaBadge({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-navy-900 border border-navy-800 p-3">
      <p className="text-xs font-medium text-navy-400 uppercase mb-1">{label}</p>
      <p className="text-sm text-navy-200 font-medium">{value}</p>
    </div>
  )
}