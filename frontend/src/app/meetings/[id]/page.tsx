"use client"

import { useEffect, useRef, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import {
  FileText,
  Brain,
  Upload,
  ArrowLeft,
  CheckCircle,
  ExternalLink,
  Copy,
  Link as LinkIcon,
  Mic,
  Square,
  ClipboardPaste,
  ListTodo,
  Sparkles,
  User,
  AlertTriangle,
  Plus,
  RefreshCw,
  ArrowRightCircle,
} from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"
import { categoryBadgeClass, taskTypeMeta, TASK_TYPES } from "@/lib/task-utils"

const STATUSES = ["pending", "in_progress", "blocked", "review", "completed", "cancelled"]
const CATEGORIES = [
  "engineering",
  "follow_up",
  "client_comms",
  "research",
  "review",
  "design",
  "scheduling",
  "documentation",
  "decision_needed",
  "other",
]

const STAGE_LABELS: Record<string, string> = {
  transcript: "Transcript",
  participants: "Participants",
  analysis: "AI Analysis",
  decisions: "Decisions",
  commitments: "Commitments",
  action_items: "Classified Tasks",
  comparison: "History Check",
  memory: "Memory Sync",
  followup: "Follow-up Draft",
}

export default function MeetingDetailPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [meeting, setMeeting] = useState<any>(null)
  const [summary, setSummary] = useState<any>(null)
  const [transcriptText, setTranscriptText] = useState<string | null>(null)
  const [tasks, setTasks] = useState<any[]>([])
  const [carryoverTasks, setCarryoverTasks] = useState<any[]>([])
  const [contacts, setContacts] = useState<any[]>([])
  const [pipelineStages, setPipelineStages] = useState<Record<string, any> | null>(null)
  const [pipelineStatus, setPipelineStatus] = useState<string | null>(null)

  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [processing, setProcessing] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [infoMsg, setInfoMsg] = useState<string | null>(null)

  // Transcript input tabs: upload | paste | live
  const [inputTab, setInputTab] = useState<"upload" | "paste" | "live">("upload")
  const [pastedText, setPastedText] = useState("")

  // Live microphone capture (Web Speech API)
  const [recording, setRecording] = useState(false)
  const [liveLines, setLiveLines] = useState<string[]>([])
  const [interimLine, setInterimLine] = useState("")
  const recognitionRef = useRef<any>(null)

  // Active Chrome extension live capture session synced from backend
  const [activeExtSession, setActiveExtSession] = useState<any>(null)
  const [extLiveText, setExtLiveText] = useState<string>("")

  // Manual add task
  const [showAddTask, setShowAddTask] = useState(false)
  const [newTaskDesc, setNewTaskDesc] = useState("")
  const [newTaskType, setNewTaskType] = useState("assigned")
  const [newTaskCategory, setNewTaskCategory] = useState("follow_up")
  const [newTaskOwner, setNewTaskOwner] = useState("")
  const [newTaskDeadline, setNewTaskDeadline] = useState("")
  const [taskTypeTab, setTaskTypeTab] = useState<"all" | "assigned" | "discussed" | "milestone">("all")

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn && id) {
      loadMeetingData()
    }
  }, [isLoggedIn, authLoading, id, router])

  // Poll for active Chrome extension live capture for this meeting
  useEffect(() => {
    if (!isLoggedIn || !id) return
    const checkLive = async () => {
      try {
        const res = await api.getLiveCaptureStatus()
        if (!res.ok) return
        const data = await res.json()
        const match = (data.active_sessions || []).find((s: any) => s.meeting_id === id)
        if (match) {
          setActiveExtSession(match)
          const tRes = await api.getLiveCaptureTranscript(match.session_id)
          if (tRes.ok) {
            const td = await tRes.json()
            if (td.text) {
              setExtLiveText(td.text)
              setTranscriptText(td.text)
            }
          }
        } else {
          setActiveExtSession((prev: any) => {
            if (prev) {
              // Session just stopped -> reload full meeting/tasks!
              loadMeetingData()
            }
            return null
          })
        }
      } catch {}
    }
    checkLive()
    const timer = setInterval(checkLive, 3000)
    return () => clearInterval(timer)
  }, [isLoggedIn, id])

  async function handleStopExtensionCapture() {
    if (!activeExtSession) return
    setProcessing(true)
    setErrorMsg(null)
    try {
      const res = await api.stopLiveCapture(activeExtSession.session_id, {
        meeting_id: id,
        auto_process: true,
      })
      if (res.ok) {
        setActiveExtSession(null)
        setInfoMsg("Live recording stopped! Transcript saved and tasks automatically classified & assigned.")
        await loadMeetingData()
      }
    } catch (e: any) {
      setErrorMsg(e.message || "Failed to stop live capture")
    } finally {
      setProcessing(false)
    }
  }

  async function loadMeetingData() {
    setLoading(true)
    setErrorMsg(null)
    try {
      const [mRes, sRes, tRes, aiRes, coRes, cRes, pRes] = await Promise.all([
        api.getMeeting(id),
        api.getSummary(id).catch(() => null),
        api.getTranscriptText(id).catch(() => null),
        api.getActionItems(id).catch(() => null),
        api.getCarryoverTasks(id).catch(() => null),
        api.getContacts({ limit: 100 }).catch(() => null),
        api.getProcessingStatus(id).catch(() => null),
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
      if (sRes && sRes.ok) setSummary(await sRes.json())
      if (tRes && tRes.ok) {
        const td = await tRes.json()
        setTranscriptText(td.raw_text || null)
        if (td.raw_text && !pastedText) setPastedText(td.raw_text)
      }
      if (aiRes && aiRes.ok) setTasks(await aiRes.json())
      if (coRes && coRes.ok) setCarryoverTasks(await coRes.json())
      if (cRes && cRes.ok) setContacts(await cRes.json())
      if (pRes && pRes.ok) {
        const pd = await pRes.json()
        setPipelineStatus(pd.status)
        if (pd.stages && Object.keys(pd.stages).length) {
          setPipelineStages(pd.stages)
        }
      }
    } catch (e: any) {
      setErrorMsg(e.message || "Failed to load meeting data")
    } finally {
      setLoading(false)
    }
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await api.uploadTranscript(id, file, true)
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        setErrorMsg(err.detail || "Upload failed")
        return
      }
      setInfoMsg("Transcript uploaded! Summary generated and tasks classified automatically.")
      await loadMeetingData()
    } catch (err: any) {
      setErrorMsg(err.message || "Upload failed")
    } finally {
      setUploading(false)
      e.target.value = ""
    }
  }

  async function handleSubmitPastedTranscript(e?: React.FormEvent) {
    if (e) e.preventDefault()
    if (!pastedText.trim()) return
    setUploading(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await api.submitTranscriptText(id, pastedText.trim(), "pasted_transcript.txt", true)
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        setErrorMsg(err.detail || "Failed to save transcript")
        return
      }
      setInfoMsg("Transcript saved! Tasks have been automatically classified and assigned.")
      await loadMeetingData()
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to save transcript")
    } finally {
      setUploading(false)
    }
  }

  function startLiveMicCapture() {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    if (!SpeechRecognition) {
      setErrorMsg("Live browser speech recognition is not supported in this browser. Use Chrome/Edge, upload an audio file, or paste your transcript.")
      return
    }
    setErrorMsg(null)
    const recognition = new SpeechRecognition()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = "en-US"

    recognition.onresult = (event: any) => {
      let interim = ""
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript
        if (event.results[i].isFinal) {
          setLiveLines((prev) => [...prev, `Speaker 1: ${transcript.trim()}`])
        } else {
          interim += transcript
        }
      }
      setInterimLine(interim)
    }
    recognition.onerror = (event: any) => {
      console.error("Speech recognition error:", event.error)
      if (event.error === "not-allowed") {
        setErrorMsg("Microphone permission denied. Allow mic access in your browser settings.")
        setRecording(false)
      }
    }
    recognition.onend = () => {
      setInterimLine("")
      if (recognitionRef.current === recognition && recording) {
        try { recognition.start() } catch {}
      }
    }

    recognitionRef.current = recognition
    setLiveLines([])
    setRecording(true)
    recognition.start()
  }

  async function stopLiveMicAndClassify() {
    const rec = recognitionRef.current
    recognitionRef.current = null
    setRecording(false)
    if (rec) {
      try { rec.stop() } catch {}
    }
    const finalTranscript = [...liveLines, interimLine ? `Speaker 1: ${interimLine}` : ""]
      .filter(Boolean)
      .join("\n")
      .trim()
    setInterimLine("")

    if (!finalTranscript) {
      setErrorMsg("No speech detected from microphone.")
      return
    }

    setUploading(true)
    setErrorMsg(null)
    try {
      const res = await api.submitTranscriptText(id, finalTranscript, "live_mic_transcript.txt", true)
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        setErrorMsg(err.detail || "Failed to save live transcript")
        return
      }
      setInfoMsg("Live call transcript saved! Meeting ended and tasks classified automatically.")
      await loadMeetingData()
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to save live transcript")
    } finally {
      setUploading(false)
    }
  }

  async function handleEndMeetingAndClassify() {
    setProcessing(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await api.processMeeting(id)
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err.detail || "Task classification pipeline failed")
      }
      const data = await res.json()
      setPipelineStages(data.stages || {})
      setPipelineStatus(data.overall_status)
      setInfoMsg("Meeting processed! Tasks classified, assigned, and ready to track.")
      await loadMeetingData()
    } catch (e: any) {
      setErrorMsg(e.message || "Processing failed")
    } finally {
      setProcessing(false)
    }
  }

  async function handleUpdateTask(taskId: string, patch: any, isCarryover = false) {
    try {
      const res = await api.updateActionItem(taskId, patch)
      if (res.ok) {
        const updated = await res.json()
        if (isCarryover) {
          setCarryoverTasks((prev) =>
            prev.map((t) => (t.id === taskId ? { ...updated, is_carryover: true } : t))
          )
        } else {
          setTasks((prev) => prev.map((t) => (t.id === taskId ? updated : t)))
        }
      }
    } catch {}
  }

  async function handleCreateTask(e: React.FormEvent) {
    e.preventDefault()
    if (!newTaskDesc.trim()) return
    try {
      const res = await api.createActionItem({
        meeting_id: id,
        description: newTaskDesc.trim(),
        task_type: newTaskType,
        category: newTaskCategory,
        owner_id: newTaskOwner || null,
        deadline: newTaskDeadline ? new Date(newTaskDeadline).toISOString() : null,
        priority: newTaskType === "milestone" ? 1 : 3,
        status: "pending",
      })
      if (res.ok) {
        const created = await res.json()
        setTasks((prev) => [...prev, created])
        setNewTaskDesc("")
        setNewTaskDeadline("")
        setShowAddTask(false)
      }
    } catch {}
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

  const completedCount = tasks.filter((t) => t.status === "completed").length
  const taskProgress = tasks.length
    ? Math.round(tasks.reduce((sum, t) => sum + (t.progress_percent ?? 0), 0) / tasks.length)
    : 0

  return (
    <div className="max-w-5xl mx-auto py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button asChild variant="outline">
          <Link href="/meetings">
            <ArrowLeft className="mr-2 w-4 h-4" /> Back to meetings
          </Link>
        </Button>
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline">
            <Link href={`/meetings/${id}/processing`}>Pipeline View</Link>
          </Button>
          <Button asChild variant="outline">
            <Link href={`/meetings/${id}/review`}>Review Results</Link>
          </Button>
          <Button
            onClick={handleEndMeetingAndClassify}
            disabled={processing || (!transcriptText && !pastedText.trim())}
            className="bg-accent-600 hover:bg-accent-700 text-white"
          >
            {processing ? (
              <><RefreshCw className="mr-2 w-4 h-4 animate-spin" /> Classifying...</>
            ) : (
              <><Sparkles className="mr-2 w-4 h-4" /> End Meeting &amp; Classify Tasks</>
            )}
          </Button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-lg bg-red-900/25 border border-red-800 text-red-300 text-sm">
          {errorMsg}
        </div>
      )}
      {infoMsg && (
        <div className="p-3 rounded-lg bg-emerald-900/25 border border-emerald-800 text-emerald-300 text-sm">
          {infoMsg}
        </div>
      )}

      {/* Active Extension Live Recording Banner */}
      {activeExtSession && (
        <div className="card border border-red-600/60 bg-red-950/20 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="w-3 h-3 rounded-full bg-red-500 animate-pulse" />
              <div>
                <p className="text-sm font-bold text-red-200">Live Recording Active (Extension)</p>
                <p className="text-xs text-navy-300">
                  Capturing from {activeExtSession.platform} · {activeExtSession.line_count || 0} transcript lines captured so far
                </p>
              </div>
            </div>
            <Button
              onClick={handleStopExtensionCapture}
              disabled={processing}
              className="bg-red-600 hover:bg-red-700 text-white"
            >
              <Square className="mr-2 w-4 h-4" /> Stop &amp; Classify Tasks
            </Button>
          </div>
          {extLiveText && (
            <div className="rounded-lg bg-navy-950 border border-navy-800 p-3 max-h-40 overflow-y-auto text-xs text-navy-200 font-mono whitespace-pre-wrap">
              {extLiveText}
            </div>
          )}
        </div>
      )}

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
            value={new Date(meeting.meeting_date).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
          />
          <MetaBadge
            label="Timezone"
            value={meeting.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "Local"}
          />
          <MetaBadge label="Type" value={meeting.meeting_type || "Not specified"} />
          <MetaBadge label="Status" value={meeting.status} />
          {meeting.platform && <MetaBadge label="Platform" value={meeting.platform} />}
        </div>

        {meeting.meeting_url && (
          <div className="mb-4 p-3 rounded-lg bg-navy-900 border border-navy-800 flex items-center justify-between gap-4">
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs text-navy-400">
                <LinkIcon className="w-3.5 h-3.5" /> Meeting Link
              </div>
              <code className="text-sm text-accent-300 break-all">{meeting.meeting_url}</code>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                onClick={() => navigator.clipboard.writeText(meeting.meeting_url)}
                className="p-2 text-navy-400 hover:text-navy-200 transition-colors"
                title="Copy link"
              >
                <Copy className="w-4 h-4" />
              </button>
              <Button asChild size="sm" className="bg-accent-600 hover:bg-accent-700 text-white">
                <a href={meeting.meeting_url} target="_blank" rel="noopener noreferrer">
                  <ExternalLink className="mr-1.5 w-3.5 h-3.5" /> Join
                </a>
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Carryover Tasks from Previous Meetings (shown automatically inside the next meeting!) */}
      {carryoverTasks.length > 0 && (
        <section className="card border border-amber-700/40 bg-amber-950/10">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-bold text-amber-200 flex items-center gap-2">
                <ArrowRightCircle className="w-5 h-5 text-amber-400" />
                Carried Over From Previous Meetings ({carryoverTasks.length})
              </h2>
              <p className="text-xs text-navy-400 mt-0.5">
                Open &amp; assigned tasks automatically surfaced for follow-up in this meeting
              </p>
            </div>
            <Link href="/tasks" className="text-xs text-accent-400 hover:underline">
              Open Task Tracker →
            </Link>
          </div>
          <div className="space-y-2.5">
            {carryoverTasks.map((t) => (
              <TaskRow
                key={t.id}
                task={t}
                contacts={contacts}
                onUpdate={(patch) => handleUpdateTask(t.id, patch, true)}
                showSourceMeeting
              />
            ))}
          </div>
        </section>
      )}

      {/* Transcript Input: Upload / Paste / Live Mic */}
      <section className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
              <FileText className="w-5 h-5 text-accent-400" /> Meeting / Call Transcript
            </h2>
            <p className="text-navy-400 text-xs mt-0.5">
              Upload a transcript/recording, paste call notes, or record live from your microphone
            </p>
          </div>
          <div className="flex rounded-lg border border-navy-700 bg-navy-950 p-1 text-xs">
            <button
              onClick={() => setInputTab("upload")}
              className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 transition-colors ${
                inputTab === "upload" ? "bg-accent-600 text-white" : "text-navy-300 hover:text-white"
              }`}
            >
              <Upload className="w-3.5 h-3.5" /> Upload File / Audio
            </button>
            <button
              onClick={() => setInputTab("paste")}
              className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 transition-colors ${
                inputTab === "paste" ? "bg-accent-600 text-white" : "text-navy-300 hover:text-white"
              }`}
            >
              <ClipboardPaste className="w-3.5 h-3.5" /> Paste Text
            </button>
            <button
              onClick={() => setInputTab("live")}
              className={`px-3 py-1.5 rounded-md flex items-center gap-1.5 transition-colors ${
                inputTab === "live" ? "bg-accent-600 text-white" : "text-navy-300 hover:text-white"
              }`}
            >
              <Mic className="w-3.5 h-3.5" /> Live Record
            </button>
          </div>
        </div>

        {inputTab === "upload" && (
          <div className="flex flex-wrap items-center justify-between gap-4 p-5 rounded-lg border border-dashed border-navy-700 bg-navy-950/60">
            <div className="text-sm text-navy-300">
              Supports <span className="text-navy-100 font-medium">.txt, .md, .vtt, .srt, .pdf, .docx</span> and call recordings{" "}
              <span className="text-navy-100 font-medium">.wav, .mp3, .webm, .m4a, .ogg</span>
            </div>
            <label className="flex items-center gap-2 px-4 py-2 rounded-lg bg-accent-600 hover:bg-accent-700 text-white text-sm font-medium cursor-pointer transition-colors">
              <Upload className="w-4 h-4" />
              <span>{transcriptText ? "Replace & Re-classify" : "Upload & Classify"}</span>
              <input
                type="file"
                accept=".txt,.md,.vtt,.srt,.pdf,.docx,.wav,.mp3,.webm,.m4a,.ogg"
                className="hidden"
                onChange={handleUpload}
                disabled={uploading}
              />
            </label>
          </div>
        )}

        {inputTab === "paste" && (
          <form onSubmit={handleSubmitPastedTranscript} className="space-y-3">
            <textarea
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              rows={7}
              placeholder="Paste meeting or phone call transcript here (e.g., Rahul: I will send the API spec by Friday...)"
              className="w-full rounded-lg border border-navy-700 bg-navy-950 p-3 text-sm text-navy-100 placeholder-navy-500 font-mono focus:border-accent-500 focus:outline-none"
            />
            <div className="flex justify-end">
              <Button type="submit" disabled={uploading || !pastedText.trim()} className="bg-accent-600 hover:bg-accent-700 text-white">
                <Sparkles className="mr-2 w-4 h-4" /> Save Transcript &amp; Classify Tasks
              </Button>
            </div>
          </form>
        )}

        {inputTab === "live" && (
          <div className="space-y-3 p-4 rounded-lg border border-navy-800 bg-navy-950">
            <div className="flex items-center justify-between gap-3">
              <div className="text-sm text-navy-300">
                {recording
                  ? "Listening to microphone... speak normally and click Stop & Classify when the meeting/call ends."
                  : "Start live transcription directly from your microphone (works great for calls and in-person meetings)."}
              </div>
              {!recording ? (
                <Button onClick={startLiveMicCapture} disabled={uploading} className="bg-emerald-600 hover:bg-emerald-700 text-white shrink-0">
                  <Mic className="mr-2 w-4 h-4" /> Start Listening
                </Button>
              ) : (
                <Button onClick={stopLiveMicAndClassify} disabled={uploading} className="bg-red-600 hover:bg-red-700 text-white shrink-0">
                  <Square className="mr-2 w-4 h-4" /> Stop &amp; Classify Tasks
                </Button>
              )}
            </div>
            {(liveLines.length > 0 || interimLine) && (
              <div className="rounded-lg bg-navy-900 border border-navy-800 p-3 max-h-52 overflow-y-auto text-xs text-navy-200 font-mono space-y-1">
                {liveLines.map((line, i) => (
                  <div key={i}>{line}</div>
                ))}
                {interimLine && <div className="text-navy-400 italic">Speaker 1: {interimLine}</div>}
              </div>
            )}
          </div>
        )}

        {uploading && (
          <div className="flex items-center gap-3 mt-4 text-sm text-accent-300">
            <RefreshCw className="w-4 h-4 animate-spin" />
            <span>Extracting transcript, generating summary, and automatically classifying tasks...</span>
          </div>
        )}
      </section>

      {/* Pipeline Process Breakdown */}
      {(pipelineStages || pipelineStatus) && (
        <section className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
              <Brain className="w-5 h-5 text-purple-400" /> Agent Processing Steps
            </h2>
            <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-900/30 text-emerald-300 capitalize">
              {(pipelineStatus || "completed").replace("_", " ")}
            </span>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
            {Object.entries(STAGE_LABELS).map(([key, label]) => {
              const stage = pipelineStages?.[key]
              const done = stage !== undefined
              const hasErr = Boolean(stage?.error)
              return (
                <div
                  key={key}
                  className={`p-3 rounded-lg border text-xs ${
                    done
                      ? hasErr
                        ? "border-red-800 bg-red-950/20 text-red-300"
                        : "border-emerald-800/60 bg-emerald-950/15 text-emerald-200"
                      : "border-navy-800 bg-navy-900 text-navy-400"
                  }`}
                >
                  <div className="font-semibold flex items-center gap-1.5 mb-1">
                    {done && !hasErr && <CheckCircle className="w-3.5 h-3.5 text-emerald-400" />}
                    {label}
                  </div>
                  {stage?.count !== undefined && <div>Count: {stage.count}</div>}
                  {stage?.assigned_tasks !== undefined && <div>Assigned Tasks: {stage.assigned_tasks}</div>}
                  {stage?.discussed_tasks !== undefined && <div>Discussed Tasks: {stage.discussed_tasks}</div>}
                  {stage?.milestones !== undefined && <div>Milestones: {stage.milestones}</div>}
                  {stage?.assigned !== undefined && stage?.assigned_tasks === undefined && <div>Assigned: {stage.assigned}</div>}
                  {stage?.categories && Object.keys(stage.categories).length > 0 && (
                    <div className="text-[11px] text-navy-300 mt-1">
                      {Object.entries(stage.categories).map(([c, n]) => `${c.replace("_", " ")}: ${String(n)}`).join(", ")}
                    </div>
                  )}
                  {stage?.error && <div className="text-red-400 mt-1">{stage.error}</div>}
                </div>
              )
            })}
          </div>
        </section>
      )}

      {/* Classified Tasks & Action Items for THIS meeting */}
      <section className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
              <ListTodo className="w-5 h-5 text-orange-400" /> Classified Tasks &amp; Milestones ({tasks.length})
            </h2>
            <p className="text-xs text-navy-400 mt-0.5">
              {completedCount}/{tasks.length} completed · Progress {taskProgress}% · Open items carry into the next meeting &amp; schedule
            </p>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" onClick={() => setShowAddTask(!showAddTask)}>
              <Plus className="mr-1 w-3.5 h-3.5" /> Add Item
            </Button>
            <Button asChild size="sm" className="bg-accent-600 hover:bg-accent-700 text-white">
              <Link href="/tasks">View What-To-Do Schedule</Link>
            </Button>
          </div>
        </div>

        {/* Type filter tabs */}
        <div className="flex flex-wrap gap-2 mb-4">
          {([
            ["all", `All (${tasks.length})`],
            ["assigned", `Assigned Tasks (${tasks.filter((t) => (t.task_type || "assigned") === "assigned").length})`],
            ["discussed", `Discussed Tasks (${tasks.filter((t) => t.task_type === "discussed").length})`],
            ["milestone", `Milestones (${tasks.filter((t) => t.task_type === "milestone").length})`],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setTaskTypeTab(key)}
              className={`px-3 py-1 rounded-full text-xs font-medium border transition-colors ${
                taskTypeTab === key
                  ? "bg-accent-600 border-accent-500 text-white"
                  : "bg-navy-900 border-navy-700 text-navy-300 hover:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {tasks.length > 0 && (
          <div className="h-2 w-full rounded-full bg-navy-800 overflow-hidden mb-4">
            <div
              className="h-full bg-gradient-to-r from-accent-600 to-emerald-500 transition-all"
              style={{ width: `${taskProgress}%` }}
            />
          </div>
        )}

        {showAddTask && (
          <form onSubmit={handleCreateTask} className="mb-4 p-4 rounded-lg bg-navy-900 border border-navy-700 space-y-3">
            <input
              type="text"
              value={newTaskDesc}
              onChange={(e) => setNewTaskDesc(e.target.value)}
              placeholder="Task or milestone description..."
              required
              className="w-full px-3 py-2 rounded-md border border-navy-700 bg-navy-950 text-navy-100 text-sm"
            />
            <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
              <select
                value={newTaskType}
                onChange={(e) => setNewTaskType(e.target.value)}
                className="px-3 py-2 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
              >
                <option value="assigned">Assigned Task</option>
                <option value="discussed">Discussed Task</option>
                <option value="milestone">Milestone</option>
              </select>
              <select
                value={newTaskCategory}
                onChange={(e) => setNewTaskCategory(e.target.value)}
                className="px-3 py-2 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c.replace("_", " ")}</option>
                ))}
              </select>
              <select
                value={newTaskOwner}
                onChange={(e) => setNewTaskOwner(e.target.value)}
                className="px-3 py-2 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
              >
                <option value="">Unassigned</option>
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>{c.full_name}</option>
                ))}
              </select>
              <input
                type="date"
                value={newTaskDeadline}
                onChange={(e) => setNewTaskDeadline(e.target.value)}
                className="px-3 py-2 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" size="sm" variant="outline" onClick={() => setShowAddTask(false)}>Cancel</Button>
              <Button type="submit" size="sm" className="bg-accent-600 hover:bg-accent-700 text-white">Save Item</Button>
            </div>
          </form>
        )}

        {tasks.length === 0 ? (
          <div className="text-center py-8 text-navy-500 text-sm">
            No items extracted yet. Upload, paste, or record a transcript above to classify assigned tasks, discussed tasks, and milestones automatically.
          </div>
        ) : (
          <div className="space-y-2.5">
            {tasks
              .filter((t) => taskTypeTab === "all" || (t.task_type || "assigned") === taskTypeTab)
              .map((t) => (
                <TaskRow
                  key={t.id}
                  task={t}
                  contacts={contacts}
                  onUpdate={(patch) => handleUpdateTask(t.id, patch, false)}
                />
              ))}
          </div>
        )}
      </section>

      {/* AI Summary */}
      {summary && (
        <section className="card">
          <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2 mb-5">
            <Brain className="w-5 h-5 text-accent-400" /> AI Summary
          </h2>
          <div className="space-y-4">
            {summary.overview && (
              <div>
                <p className="text-xs font-medium text-navy-400 uppercase mb-1">Overview</p>
                <p className="text-navy-200 text-sm">{summary.overview}</p>
              </div>
            )}
            {summary.detailed_summary && (
              <div>
                <p className="text-xs font-medium text-navy-400 uppercase mb-1">Detailed Summary</p>
                <p className="text-navy-200 text-sm whitespace-pre-line">{summary.detailed_summary}</p>
              </div>
            )}
            {summary.topics?.length > 0 && (
              <div>
                <p className="text-xs font-medium text-navy-400 uppercase mb-2">Topics</p>
                <div className="flex flex-wrap gap-2">
                  {summary.topics.map((t: any, i: number) => (
                    <span key={i} className="px-3 py-1 rounded-lg bg-navy-800 border border-navy-700 text-xs text-navy-200">
                      {t.title}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {summary.decisions?.length > 0 && (
              <div>
                <p className="text-xs font-medium text-navy-400 uppercase mb-2">Decisions</p>
                <ul className="list-disc list-inside space-y-1 text-navy-200 text-sm">
                  {summary.decisions.map((d: string, i: number) => <li key={i}>{d}</li>)}
                </ul>
              </div>
            )}
            {summary.unresolved_questions?.length > 0 && (
              <div>
                <p className="text-xs font-medium text-navy-400 uppercase mb-2">Unresolved Questions</p>
                <ul className="list-disc list-inside space-y-1 text-navy-200 text-sm">
                  {summary.unresolved_questions.map((q: string, i: number) => <li key={i}>{q}</li>)}
                </ul>
              </div>
            )}
            {summary.key_takeaways?.length > 0 && (
              <div>
                <p className="text-xs font-medium text-navy-400 uppercase mb-2">Key Takeaways</p>
                <ul className="list-disc list-inside space-y-1 text-navy-200 text-sm">
                  {summary.key_takeaways.map((k: string, i: number) => <li key={i}>{k}</li>)}
                </ul>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Transcript text preview */}
      {transcriptText && (
        <section className="card">
          <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2 mb-4">
            <FileText className="w-5 h-5 text-navy-400" /> Saved Transcript
          </h2>
          <div className="rounded-lg border border-navy-800 bg-navy-950 p-4 max-h-96 overflow-y-auto text-sm text-navy-300 whitespace-pre-wrap font-mono">
            {transcriptText}
          </div>
        </section>
      )}
    </div>
  )
}

function TaskRow({
  task,
  contacts,
  onUpdate,
  showSourceMeeting = false,
}: {
  task: any
  contacts: any[]
  onUpdate: (patch: any) => void
  showSourceMeeting?: boolean
}) {
  const tm = taskTypeMeta(task.task_type)
  return (
    <div
      className={`p-3.5 rounded-lg border transition-colors ${
        task.is_overdue
          ? "bg-red-950/20 border-red-800/70"
          : task.status === "completed"
          ? "bg-emerald-950/15 border-emerald-800/50"
          : "bg-navy-900 border-navy-800"
      }`}
    >
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${tm.badgeClass}`}>
              {tm.label}
            </span>
            <span className={`px-2 py-0.5 rounded border text-[11px] font-medium capitalize ${categoryBadgeClass(task.category)}`}>
              {(task.category || "other").replace("_", " ")}
            </span>
            <span className="px-2 py-0.5 rounded bg-navy-800 text-navy-300 text-[11px]">
              P{task.priority}
            </span>
            {task.estimated_minutes && (
              <span className="text-[11px] text-navy-400">~{task.estimated_minutes}m</span>
            )}
            {task.is_overdue && (
              <span className="px-2 py-0.5 rounded bg-red-900/40 text-red-300 text-[11px] flex items-center gap-1">
                <AlertTriangle className="w-3 h-3" /> Overdue
              </span>
            )}
            {showSourceMeeting && task.meeting_title && (
              <Link href={`/meetings/${task.meeting_id}`} className="text-[11px] text-accent-400 hover:underline">
                From: {task.meeting_title}
              </Link>
            )}
          </div>
          <p className={`text-sm ${task.status === "completed" ? "line-through text-navy-500" : "text-navy-100"}`}>
            {task.description}
          </p>
          <div className="flex items-center gap-3 text-[11px] text-navy-400">
            <div className="w-28 h-1.5 rounded-full bg-navy-800 overflow-hidden">
              <div
                className={`h-full ${task.status === "completed" ? "bg-emerald-500" : "bg-accent-500"}`}
                style={{ width: `${task.progress_percent ?? 0}%` }}
              />
            </div>
            <span>{task.progress_percent ?? 0}%</span>
            {task.deadline && <span>Due {new Date(task.deadline).toLocaleDateString()}</span>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <select
            value={task.task_type || "assigned"}
            onChange={(e) => onUpdate({ task_type: e.target.value })}
            className="px-2 py-1 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
            title="Reclassify"
          >
            {TASK_TYPES.map((tt) => (
              <option key={tt} value={tt}>
                {tt === "milestone" ? "Milestone" : tt === "discussed" ? "Discussed" : "Assigned"}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-1">
            <User className="w-3.5 h-3.5 text-navy-500" />
            <select
              value={task.owner_id || ""}
              onChange={(e) => onUpdate({ owner_id: e.target.value || null })}
              className="px-2 py-1 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs"
            >
              <option value="">{task.owner_name ? `${task.owner_name} (unlinked)` : "Unassigned"}</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>{c.full_name}</option>
              ))}
            </select>
          </div>
          <select
            value={task.status}
            onChange={(e) => onUpdate({ status: e.target.value })}
            className="px-2 py-1 rounded-md border border-navy-700 bg-navy-950 text-navy-200 text-xs capitalize"
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>{s.replace("_", " ")}</option>
            ))}
          </select>
        </div>
      </div>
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
