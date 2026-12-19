"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { FileText, Upload, Search, ExternalLink, Trash2 } from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

interface TranscriptItem {
  id: string
  meeting_id: string
  filename: string
  status: string
  preview?: string
  char_count?: number
  created_at: string
  meeting: {
    title: string
    meeting_date: string | null
    platform?: string | null
    status?: string | null
  }
}

export default function TranscriptsPage() {
  const router = useRouter()
  const { isLoggedIn, loading: authLoading } = useAuth()
  const [transcripts, setTranscripts] = useState<TranscriptItem[]>([])
  const [liveSessions, setLiveSessions] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState("")

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn) {
      loadTranscripts()
      const checkLive = async () => {
        try {
          const res = await api.getLiveCaptureStatus()
          if (res.ok) {
            const d = await res.json()
            setLiveSessions(d.active_sessions || [])
          }
        } catch {}
      }
      checkLive()
      const t = setInterval(() => {
        checkLive()
        loadTranscripts(true)
      }, 4000)
      return () => clearInterval(t)
    }
  }, [isLoggedIn, authLoading, router, search])

  async function loadTranscripts(silent = false) {
    if (!silent) setLoading(true)
    try {
      const res = await api.getTranscripts(search.trim() || undefined)
      if (res.ok) {
        setTranscripts(await res.json())
      }
    } catch (e) {
      console.error("Failed to load transcripts:", e)
    } finally {
      if (!silent) setLoading(false)
    }
  }

  async function handleDelete(transcriptId: string) {
    if (!confirm("Are you sure you want to delete this transcript?")) return
    try {
      const res = await api.deleteTranscript(transcriptId)
      if (res.ok || res.status === 204) {
        setTranscripts((prev) => prev.filter((t) => t.id !== transcriptId))
      }
    } catch (e) {
      console.error("Failed to delete transcript:", e)
    }
  }

  if (loading || authLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-50">Transcripts</h1>
          <p className="text-navy-400 mt-1">All uploaded, pasted, and live-captured meeting &amp; call transcripts</p>
        </div>
        <Button asChild className="bg-accent-600 hover:bg-accent-700 text-white">
          <Link href="/meetings/new">
            <Upload className="mr-2 w-4 h-4" /> New Meeting / Upload Transcript
          </Link>
        </Button>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search transcripts by meeting, filename, or content..."
          className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      </div>

      {liveSessions.length > 0 && (
        <div className="card border border-red-600/60 bg-red-950/20 space-y-2">
          {liveSessions.map((s) => (
            <div key={s.session_id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-red-500 animate-pulse" />
                <span className="text-red-200 font-semibold">Live Recording: {s.meeting_title || s.platform}</span>
                <span className="text-xs text-navy-300">({s.line_count || 0} lines captured)</span>
              </div>
              {s.meeting_id && (
                <Link href={`/meetings/${s.meeting_id}`} className="text-xs text-accent-400 hover:underline">
                  Open live transcript →
                </Link>
              )}
            </div>
          ))}
        </div>
      )}

      {!transcripts.length ? (
        <div className="card text-center py-20">
          <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-navy-600">
            <FileText className="w-10 h-10" />
          </div>
          <h3 className="text-lg font-medium text-navy-300 mb-2">No transcripts yet</h3>
          <p className="text-navy-500 text-sm mb-6 max-w-sm mx-auto">
            Open any meeting to upload a transcript/audio file, paste call notes, or record live from your mic or the Chrome extension.
          </p>
          <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3">
            <Link href="/meetings">
              <Upload className="mr-2 w-4 h-4" /> Go to Meetings
            </Link>
          </Button>
        </div>
      ) : (
        <div className="overflow-x-auto card p-0">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-navy-800 text-navy-400 text-xs uppercase tracking-wider">
                <th className="p-4 font-medium">Transcript</th>
                <th className="p-4 font-medium">Meeting</th>
                <th className="p-4 font-medium">Date</th>
                <th className="p-4 font-medium">Status</th>
                <th className="p-4 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {transcripts.map((t) => (
                <tr key={t.id} className="border-b border-navy-800 hover:bg-navy-900/50 transition-colors">
                  <td className="p-4">
                    <div className="flex items-center gap-2">
                      <FileText className="w-4 h-4 text-accent-400 shrink-0" />
                      <div>
                        <div className="text-navy-100 font-medium text-sm">{t.filename}</div>
                        {t.preview && (
                          <div className="text-xs text-navy-500 truncate max-w-xs">{t.preview}</div>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="p-4">
                    <Link href={`/meetings/${t.meeting_id}`} className="text-navy-200 font-medium hover:text-accent-400 text-sm">
                      {t.meeting.title}
                    </Link>
                  </td>
                  <td className="p-4 text-navy-400 text-sm">
                    {t.meeting.meeting_date ? new Date(t.meeting.meeting_date).toLocaleDateString() : "—"}
                  </td>
                  <td className="p-4">
                    <span className={`inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${
                      t.status === "extracted"
                        ? "bg-emerald-900/30 text-emerald-400"
                        : t.status === "failed"
                        ? "bg-red-900/30 text-red-400"
                        : "bg-navy-800 text-navy-300"
                    }`}>
                      {t.status}
                    </span>
                  </td>
                  <td className="p-4 text-right">
                    <div className="flex gap-2 justify-end">
                      <Button asChild variant="ghost" size="sm">
                        <Link href={`/meetings/${t.meeting_id}`} className="p-2">
                          <ExternalLink className="w-4 h-4" />
                        </Link>
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => handleDelete(t.id)} className="hover:text-red-400">
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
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
