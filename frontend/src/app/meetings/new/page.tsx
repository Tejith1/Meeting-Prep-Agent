"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { ArrowLeft, Calendar, Clock, Users } from "lucide-react"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"

export default function NewMeetingPage() {
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    meeting_date: "",
    meeting_type: "",
    meeting_link: "",
    participant_ids: [] as string[],
  })
  const [contacts, setContacts] = useState<{ id: string; full_name: string }[]>([])
  const [loading, setLoading] = useState(false)
  const [contactLoading, setContactLoading] = useState(true)
  const router = useRouter()

  useEffect(() => {
    api.getContacts({ limit: 100 })
      .then((res) => res.json())
      .then((data: any) => {
        setContacts(Array.isArray(data) ? data.map((c: any) => ({ id: c.id, full_name: c.full_name })) : [])
        setContactLoading(false)
      })
      .catch(() => setContactLoading(false))
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await api.createMeeting({
        title: formData.title,
        description: formData.description || undefined,
        meeting_date: formData.meeting_date,
        meeting_type: formData.meeting_type || undefined,
        meeting_link: formData.meeting_link || undefined,
        participant_ids: formData.participant_ids,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        alert(err.detail || "Failed to create meeting")
        return
      }
      const data = await res.json()
      router.push(`/meetings/${data.id}`)
    } catch {
      alert("Failed to create meeting")
    } finally {
      setLoading(false)
    }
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

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Meeting link</label>
            <input
              type="url"
              value={formData.meeting_link}
              onChange={(e) => setFormData({ ...formData, meeting_link: e.target.value })}
              placeholder="https://zoom.us/j/123456789 or https://meet.google.com/abc-defg-hij"
              className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
            />
            <p className="text-xs text-navy-500 mt-1">Paste your meeting URL for automatic notifications and recording</p>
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