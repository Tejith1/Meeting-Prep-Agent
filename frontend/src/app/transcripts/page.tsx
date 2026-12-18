"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { FileText, Upload, Search, ExternalLink, Copy, Calendar, Trash2 } from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

interface Transcript {
  id: string
  meeting_id: string
  title: string
  filename: string
  status: string
  created_at: string
  meeting: {
    title: string
    meeting_date: string
  }
}

export default function TranscriptsPage() {
  const router = useRouter()
  const { isLoggedIn, loading: authLoading } = useAuth()
  const [transcripts, setTranscripts] = useState<Transcript[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState("")

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn) {
      loadTranscripts()
    }
  }, [isLoggedIn, authLoading, router, search])

  async function loadTranscripts() {
    setLoading(true)
    try {
      const res = await api.getMeetings({ limit: 100, status: "completed" })
      const data = await res.json()
      const validTranscripts = data.filter((t: any) => t.transcript_id).map((t: any) => ({
        id: t.transcript_id,
        meeting_id: t.id,
        title: t.title,
        filename: t.transcript_filename || 'transcript.txt',
        status: 'extracted',
        created_at: t.created_at,
        meeting: {
          title: t.title,
          meeting_date: t.meeting_date
        }
      }))
      setTranscripts(validTranscripts)
    } catch (e) {
      console.error('Failed to load transcripts:', e)
    } finally {
      setLoading(false)
    }
  }

  async function handleDelete(transcriptId: string) {
    if (!confirm("Are you sure you want to delete this transcript?")) return
    try {
      await api.getTranscript(transcriptId).then(async (res) => {
        if (res.ok) {
          const data = await res.json()
          if (data.filename) {
            // Delete file from storage
          }
        }
        await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/transcripts/${transcriptId}`, {
          method: "DELETE",
          headers: { Authorization: `Bearer ${localStorage.getItem("token")}` }
        })
      })
      loadTranscripts()
    } catch (e) {
      console.error('Failed to delete transcript:', e)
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
          <p className="text-navy-400 mt-1">Manage uploaded meeting transcripts</p>
        </div>
        <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white">
          <Link href="/meetings/new">
            <Upload className="mr-2 w-4 h-4" /> Upload New Transcript
          </Link>
        </Button>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search transcripts..."
          className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      </div>

      {!transcripts.length ? (
        <div className="card text-center py-20">
          <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-navy-600">
            <FileText className="w-10 h-10" />
          </div>
          <h3 className="text-lg font-medium text-navy-300 mb-2">No transcripts yet</h3>
          <p className="text-navy-500 text-sm mb-6 max-w-xs mx-auto">
            Upload transcripts from your meetings to begin processing them with AI.
          </p>
          <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3">
            <Link href="/meetings/new">
              <Upload className="mr-2 w-4 h-4" /> Upload Transcript
            </Link>
          </Button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-navy-800 text-navy-400 text-xs uppercase tracking-wider">
                <th className="pb-3 font-medium">Filename</th>
                <th className="pb-3 font-medium">Meeting</th>
                <th className="pb-3 font-medium">Date</th>
                <th className="pb-3 font-medium">Status</th>
                <th className="pb-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {transcripts.map((t) => (
                <tr key={t.id} className="border-b border-navy-800 hover:bg-navy-900/50 transition-colors group">
                  <td className="py-3">
                    <div className="flex items-center gap-2">
                      <FileText className="w-4 h-4 text-navy-500" />
                      <span className="text-navy-200 font-medium">{t.filename}</span>
                    </div>
                  </td>
                  <td className="py-3">
                    <Link href={`/meetings/${t.meeting_id}`} className="text-navy-200 font-medium hover:text-accent-400 transition-colors">
                      {t.meeting.title}
                    </Link>
                  </td>
                  <td className="py-3 text-navy-400 text-sm">
                    {new Date(t.meeting.meeting_date).toLocaleDateString()}
                  </td>
                  <td className="py-3">
                    <span className={`inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${
                      t.status === 'extracted'
                        ? 'bg-green-900/30 text-green-400'
                        : 'bg-navy-800 text-navy-300'
                    }`}>
                      {t.status === 'extracted' ? 'Processed' : t.status}
                    </span>
                  </td>
                  <td className="py-3 text-right">
                    <div className="flex gap-2 justify-end">
                      <Button asChild variant="ghost" size="sm">
                        <a href={`/meetings/${t.meeting_id}`} className="p-2">
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => handleDelete(t.id)}>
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