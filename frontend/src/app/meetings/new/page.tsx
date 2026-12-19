"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { ArrowLeft, Calendar, Clock, Users, Link as LinkIcon, Copy, ExternalLink } from "lucide-react"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import { useAuth } from "@/context/auth-context"

export default function NewMeetingPage() {
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    meeting_date: "",
    meeting_type: "",
    participant_ids: [] as string[],
    meeting_url: "",
    platform: "",
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
    duration_minutes: 60,
  })
  const [contacts, setContacts] = useState<{ id: string; full_name: string }[]>([])
  const [loading, setLoading] = useState(false)
  const [contactLoading, setContactLoading] = useState(true)
  const router = useRouter()
  const { isLoggedIn, loading: authLoading } = useAuth()
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    api.getContacts({ limit: 100 })
      .then((res) => res.json())
      .then((data: any) => {
        setContacts(Array.isArray(data) ? data.map((c: any) => ({ id: c.id, full_name: c.full_name })) : [])
        setContactLoading(false)
      })
      .catch(() => setContactLoading(false))
  }, [isLoggedIn, authLoading, router])

  if (authLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await api.createMeeting({
        title: formData.title,
        description: formData.description || undefined,
        meeting_date: formData.meeting_date,
        meeting_type: formData.meeting_type || undefined,
        participant_ids: formData.participant_ids,
        meeting_url: formData.meeting_url || undefined,
        platform: formData.platform || undefined,
        timezone: formData.timezone || undefined,
        duration_minutes: formData.duration_minutes || undefined,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        alert(err.detail || "Failed to create meeting")
        return
      }
      const data = await res.json()
      const notified = Array.isArray(data.notified_contacts)
        ? data.notified_contacts.filter((n: any) => n.delivered_in_app || n.email_sent).length
        : 0
      if (notified > 0) {
        alert(`Meeting created! Notified ${notified} selected contact holder(s).`)
      }
      router.push(`/meetings/${data.id}`)
    } catch {
      alert("Failed to create meeting")
    } finally {
      setLoading(false)
    }
  }

  const handleCopyUrl = () => {
    navigator.clipboard.writeText(formData.meeting_url)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleGenerateLink = () => {
    // Generate an internal MeetMind room link
    const roomId = `meetmind-${Date.now()}`
    const link = `${window.location.origin}/meetings/room/${roomId}`
    setFormData({ ...formData, meeting_url: link, platform: "MeetMind Room" })
  }

  if (contactLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto py-8">
      <div className="mb-8 flex items-center gap-2">
        <Button asChild variant="outline" className="text-navy-300 hover:text-navy-100">
          <Link href="/meetings">
            <ArrowLeft className="w-4 h-4" /> Back to meetings
          </Link>
        </Button>
      </div>

      <div className="card">
        <h2 className="text-xl font-bold text-navy-50 mb-6">Create New Meeting</h2>
        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Meeting title *</label>
            <input
              type="text"
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              placeholder="Weekly sync with Rahul"
              className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Description</label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="What will be discussed?"
              rows={3}
              className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
            />
          </div>

          <div className="grid md:grid-cols-2 gap-5">
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Date & time *</label>
              <input
                type="datetime-local"
                value={formData.meeting_date}
                onChange={(e) => setFormData({ ...formData, meeting_date: e.target.value })}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Meeting type</label>
              <select
                value={formData.meeting_type}
                onChange={(e) => setFormData({ ...formData, meeting_type: e.target.value })}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
              >
                <option value="">Select type</option>
                <option value="1:1">1:1</option>
                <option value="team">Team</option>
                <option value="client">Client</option>
                <option value="interview">Interview</option>
                <option value="review">Review</option>
              </select>
            </div>
          </div>

          {/* Meeting Platform Section */}
          <div className="border-t border-navy-800 pt-5">
            <h3 className="text-sm font-medium text-navy-300 mb-4 flex items-center gap-2">
              <LinkIcon className="w-4 h-4" /> Meeting Platform & Link
            </h3>
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Meeting Platform *</label>
              <select
                value={formData.platform}
                onChange={(e) => {
                  const platform = e.target.value
                  setFormData({ ...formData, platform })
                  // Auto-generate link for MeetMind Room
                  if (platform === "MeetMind Room") {
                    handleGenerateLink()
                  }
                }}
                className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
              >
                <option value="">Select platform</option>
                <option value="MeetMind Room">MeetMind Room</option>
                <option value="Google Meet">Google Meet</option>
                <option value="Zoom">Zoom</option>
                <option value="Microsoft Teams">Microsoft Teams</option>
                <option value="custom">Other / Custom Meeting Link</option>
              </select>
            </div>

            <div className="mt-4">
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Meeting Link / Join URL *</label>
              <div className="flex gap-2">
                <input
                  type="url"
                  value={formData.meeting_url}
                  onChange={(e) => setFormData({ ...formData, meeting_url: e.target.value })}
                  placeholder="Paste or enter meeting link..."
                  className="flex-1 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
                <Button
                  type="button"
                  onClick={handleCopyUrl}
                  className="flex items-center justify-center gap-2 px-4 rounded-lg border border-navy-700 bg-navy-800 text-navy-100 hover:bg-navy-700 focus:border-accent-500"
                >
                  {copied ? "Copied!" : <Copy className="w-4 h-4" />}
                </Button>
              </div>
              <p className="text-xs text-navy-500 mt-1">
                {formData.platform === "MeetMind Room"
                  ? "Internal MeetMind meeting room link. Participants can join directly."
                  : "Enter the meeting URL for external platforms (Google Meet, Zoom, Teams, etc.)"}
              </p>
            </div>
          </div>

          {/* Timezone and Duration Section */}
          <div className="border-t border-navy-800 pt-5">
            <h3 className="text-sm font-medium text-navy-300 mb-4 flex items-center gap-2">
              <Clock className="w-4 h-4" />
              Meeting Details
            </h3>
            <div className="grid md:grid-cols-2 gap-5">
              <div>
                <label className="block text-sm font-medium text-navy-300 mb-1.5">Timezone</label>
                <select
                  value={formData.timezone}
                  onChange={(e) => setFormData({ ...formData, timezone: e.target.value })}
                  className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                >
                  <option value="UTC">UTC</option>
                  <option value="Asia/Kolkata">India Standard Time (IST)</option>
                  <option value="Asia/Calcutta">India Standard Time (Asia/Calcutta)</option>
                  <option value="America/New_York">Eastern Time (ET)</option>
                  <option value="America/Chicago">Central Time (CT)</option>
                  <option value="America/Denver">Mountain Time (MT)</option>
                  <option value="America/Los_Angeles">Pacific Time (PT)</option>
                  <option value="Europe/London">London (GMT/BST)</option>
                  <option value="Europe/Paris">Paris (CET/CEST)</option>
                  <option value="Asia/Tokyo">Tokyo (JST)</option>
                  <option value="Asia/Singapore">Singapore (SGT)</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-navy-300 mb-1.5">Duration (minutes)</label>
                <input
                  type="number"
                  min="15"
                  max="1440"
                  step="15"
                  value={formData.duration_minutes}
                  onChange={(e) => setFormData({ ...formData, duration_minutes: parseInt(e.target.value) || 60 })}
                  className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Participants</label>
            <div className="space-y-2">
              {contacts.map((c) => (
                <label key={c.id} className="flex items-center gap-3 cursor-pointer select-none group">
                  <input
                    type="checkbox"
                    checked={formData.participant_ids.includes(c.id)}
                    onChange={(e) => {
                      const ids = e.target.checked
                        ? [...formData.participant_ids, c.id]
                        : formData.participant_ids.filter((id: string) => id !== c.id)
                      setFormData({ ...formData, participant_ids: ids })
                    }}
                    className="rounded border-navy-600 bg-navy-950 text-accent-600 focus:ring-accent-500 focus:ring-1"
                  />
                  <span className="text-sm text-navy-300 group-hover:text-navy-100 transition-colors">
                    {c.full_name}
                  </span>
                </label>
              ))}
            </div>
            {contacts.length === 0 && (
              <p className="text-xs text-navy-500 italic">No contacts available. Add contacts first.</p>
            )}
          </div>

          <Button type="submit" className="w-full bg-navy-600 hover:bg-navy-700 text-white font-medium py-3 disabled:opacity-50" disabled={loading}>
            {loading ? "Creating..." : "Create Meeting"}
          </Button>
        </form>
      </div>
    </div>
  )
}