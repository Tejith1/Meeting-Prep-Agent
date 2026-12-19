"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import { Calendar, FileText, Edit2, Send, MessageSquare, CheckCircle } from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function ContactDetailPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [contact, setContact] = useState<any>(null)
  const [timeline, setTimeline] = useState<any>(null)
  const [memory, setMemory] = useState<any>(null)
  const [accountStatus, setAccountStatus] = useState<any>(null)
  const [messages, setMessages] = useState<any[]>([])
  const [msgText, setMsgText] = useState("")
  const [sending, setSending] = useState(false)
  const [msgFeedback, setMsgFeedback] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn && id) {
      loadContactData()
    }
  }, [isLoggedIn, authLoading, id, router])

  async function loadContactData() {
    setLoading(true)
    try {
      const [cRes, tRes, mRes, aRes, msgRes] = await Promise.all([
        api.getContact(id),
        api.getContactTimeline(id),
        api.getContactMemory(id),
        api.getContactAccountStatus(id).catch(() => null),
        api.getContactMessages(id).catch(() => null),
      ])
      setContact(await cRes.json())
      setTimeline(await tRes.json())
      setMemory(await mRes.json())
      if (aRes && aRes.ok) setAccountStatus(await aRes.json())
      if (msgRes && msgRes.ok) {
        const md = await msgRes.json()
        setMessages(md.messages || [])
      }
    } catch {
      alert("Failed to load contact data")
    } finally {
      setLoading(false)
    }
  }

  async function handleSend(e: React.FormEvent) {
    e.preventDefault()
    if (!msgText.trim()) return
    setSending(true)
    setMsgFeedback(null)
    try {
      const res = await api.sendContactMessage(id, msgText.trim())
      const data = await res.json()
      if (data.success) {
        setMsgText("")
        setMsgFeedback(
          data.delivered_in_app
            ? "Message forwarded directly to their MeetMind account!"
            : "Message sent via email!"
        )
        const msgRes = await api.getContactMessages(id)
        if (msgRes.ok) {
          const md = await msgRes.json()
          setMessages(md.messages || [])
        }
      } else {
        setMsgFeedback(data.detail || "Could not forward message")
      }
    } finally {
      setSending(false)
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

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-full bg-navy-700 flex items-center justify-center text-navy-50 font-semibold">
            {contact.full_name.charAt(0).toUpperCase()}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold text-navy-50">{contact.full_name}</h1>
              {accountStatus?.has_account && (
                <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs flex items-center gap-1">
                  <CheckCircle className="w-3 h-3" /> MeetMind Account Linked
                </span>
              )}
            </div>
            <p className="text-navy-400 text-sm">{contact.company || "No company"}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link href={`/contacts/${id}/gaps`}>Gaps</Link>
          </Button>
          <Button variant="outline" onClick={() => router.push("/contacts")}>
            Back
          </Button>
        </div>
      </div>

      {/* Contact info */}
      <div className="card grid md:grid-cols-3 gap-6">
        <InfoCard label="Email" value={contact.email || "—"} />
        <InfoCard label="Job Title" value={contact.job_title || "—"} />
        <InfoCard label="Phone" value={contact.phone || "—"} />
        {contact.notes && <InfoCard label="Notes" value={contact.notes} />}
      </div>

      {/* Direct Messages to Contact Account */}
      <div className="card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-navy-50 flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-emerald-400" /> Messages
          </h2>
          <span className="text-xs text-navy-400">
            {accountStatus?.has_account
              ? `Forwards live to ${accountStatus.account_name || contact.email}'s account`
              : "Forwards via email when SMTP is configured"}
          </span>
        </div>

        <div className="rounded-lg bg-navy-950 border border-navy-800 p-4 max-h-64 overflow-y-auto space-y-2.5">
          {messages.length === 0 ? (
            <p className="text-sm text-navy-500 text-center py-4">No messages exchanged yet.</p>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`p-3 rounded-lg text-sm max-w-[85%] ${
                  m.direction === "sent"
                    ? "ml-auto bg-accent-900/40 border border-accent-700/50 text-navy-100"
                    : "bg-navy-800 border border-navy-700 text-navy-200"
                }`}
              >
                <p>{m.message}</p>
                <p className="text-[10px] text-navy-400 mt-1">
                  {m.direction === "sent" ? "You" : m.sender_name || contact.full_name} ·{" "}
                  {new Date(m.created_at).toLocaleString()}
                </p>
              </div>
            ))
          )}
        </div>

        {msgFeedback && <p className="text-xs text-emerald-300">{msgFeedback}</p>}

        <form onSubmit={handleSend} className="flex gap-2">
          <input
            type="text"
            value={msgText}
            onChange={(e) => setMsgText(e.target.value)}
            placeholder={`Send a message to ${contact.full_name}...`}
            className="flex-1 px-3 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-100 text-sm"
          />
          <Button type="submit" disabled={sending || !msgText.trim()} className="bg-accent-600 hover:bg-accent-700 text-white">
            <Send className="mr-2 w-4 h-4" /> Send
          </Button>
        </form>
      </div>

      {/* Timeline */}
      <div className="card">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-bold text-navy-50">Interaction Timeline</h2>
          <span className="text-sm text-navy-400">{timeline?.total_meetings ?? 0} meetings</span>
        </div>

        {!timeline?.meetings?.length ? (
          <div className="text-center py-12">
            <div className="w-16 h-16 rounded-full bg-navy-800/50 flex items-center justify-center mx-auto mb-4 text-navy-600">
              <FileText className="w-8 h-8" />
            </div>
            <h3 className="text-lg font-medium text-navy-300 mb-2">No meetings yet</h3>
            <p className="text-navy-500 text-sm">Create a meeting with {contact.full_name} to start building your relationship timeline.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {timeline.meetings.map((m: any) => (
              <div key={m.id} className="border-l-2 border-navy-600 pl-6 py-4">
                <div className="flex items-center justify-between mb-2">
                  <Link href={`/meetings/${m.id}`} className="text-navy-200 font-medium hover:text-accent-400">
                    {m.title}
                  </Link>
                  <span className="text-xs font-medium text-navy-400 bg-navy-800 px-2 py-0.5 rounded">
                    {new Date(m.meeting_date).toLocaleDateString()}
                  </span>
                </div>
                <p className="text-navy-400 text-sm">{m.description || "No description"}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Memory */}
      <div className="card">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-bold text-navy-50">Memory</h2>
        </div>

        {!memory?.chunks?.length ? (
          <div className="text-center py-8">
            <p className="text-navy-500 text-sm">No memory chunks extracted yet. Upload a transcript to generate memory.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {memory.chunks.map((c: any) => (
              <div key={c.id} className="p-3 rounded-lg bg-navy-900 border border-navy-800 text-sm">
                <p className="text-navy-200 mb-1">{c.chunk_text}</p>
                <div className="flex items-center gap-2 text-xs text-navy-500">
                  <span className="font-medium">{c.source_type}</span>
                  <span>•</span>
                  <span>{new Date(c.meeting_date).toLocaleDateString()}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function InfoCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-navy-900 border border-navy-800 p-4">
      <p className="text-xs font-medium text-navy-400 uppercase mb-2">{label}</p>
      <p className="text-sm text-navy-200 break-words">{value}</p>
    </div>
  )
}
