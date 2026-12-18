"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import { Calendar, FileText, Brain, Edit2, ChevronRight } from "lucide-react"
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
      const [cRes, tRes, mRes] = await Promise.all([
        api.getContact(id),
        api.getContactTimeline(id),
        api.getContactMemory(id),
      ])
      setContact(await cRes.json())
      setTimeline(await tRes.json())
      setMemory(await mRes.json())
    } catch (e) {
      alert("Failed to load contact data")
    } finally {
      setLoading(false)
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
            <h1 className="text-2xl font-bold text-navy-50">{contact.full_name}</h1>
            <p className="text-navy-400 text-sm">{contact.company || "No company"}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link href={`/contacts/${id}/edit`}>
              <Edit2 className="mr-2 w-4 h-4" /> Edit
            </Link>
          </Button>
          <Button className="bg-red-600 hover:bg-red-700 text-white" onClick={() => router.push("/contacts")}>
            Back
          </Button>
        </div>
      </div>

      {/* Contact info */}
      <div className="card grid md:grid-cols-3 gap-6">
        <InfoCard label="Email" value={contact.email || "—"} icon={<Calendar />} />
        <InfoCard label="Job Title" value={contact.job_title || "—"} icon={<Calendar />} />
        <InfoCard label="Phone" value={contact.phone || "—"} icon={<Calendar />} />
        {contact.notes && (
          <InfoCard label="Notes" value={contact.notes} icon={<Calendar />} />
        )}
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
                  <span className="text-xs font-medium text-navy-600 bg-navy-800 px-2 py-0.5 rounded">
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

function InfoCard({
  label,
  value,
  icon,
}: {
  label: string
  value: string
  icon: React.ReactElement
}) {
  return (
    <div className="rounded-lg bg-navy-900 border border-navy-800 p-4">
      <p className="text-xs font-medium text-navy-400 uppercase mb-2">{label}</p>
      <p className="text-sm text-navy-200 break-words">{value}</p>
    </div>
  )
}