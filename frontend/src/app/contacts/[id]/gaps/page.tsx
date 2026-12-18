"use client"

import { useEffect, useState } from "react"
import { useRouter, useParams } from "next/navigation"
import {
  AlertTriangle, AlertCircle, Clock, Brain, ChevronRight, CheckCircle
} from "lucide-react"
import Link from "next/link"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function ContactGapsPage() {
  const router = useRouter()
  const params = useParams()
  const id = params?.id as string
  const { isLoggedIn, loading: authLoading } = useAuth()

  const [contact, setContact] = useState<any>(null)
  const [gaps, setGaps] = useState<any>(null)
  const [loading, setLoading] = useState(true)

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
      const [cRes, gRes] = await Promise.all([
        api.getContact(id),
        api.getContactGaps(id),
      ])
      setContact(await cRes.json())
      setGaps(await gRes.json())
    } catch (e) {
      alert("Failed to load gap detection data")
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

  const alerts = gaps?.alerts || []

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-6">
      <div className="flex items-center justify-between">
        <Button asChild variant="outline">
          <Link href={`/contacts/${id}`}>
            Back to contact
          </Link>
        </Button>
      </div>

      <div className="card">
        <div className="mb-6">
          <div className="flex items-center gap-4 mb-4">
            <div className="w-12 h-12 rounded-full bg-navy-700 flex items-center justify-center text-navy-50 font-semibold">
              {contact.full_name.charAt(0).toUpperCase()}
            </div>
            <div>
              <h2 className="text-2xl font-bold text-navy-50">{contact.full_name}</h2>
              <p className="text-navy-400 text-sm">{contact.company || "No company"}</p>
            </div>
          </div>
          <h3 className="text-lg font-semibold text-navy-300">Meeting Gap Detection</h3>
          <p className="text-navy-400 text-sm mt-1">
            Identifies unresolved topics and pending commitments from previous meetings
          </p>
        </div>

        {alerts.length === 0 ? (
          <div className="text-center py-16">
            <div className="w-24 h-24 rounded-full bg-green-900/20 flex items-center justify-center mx-auto mb-6 text-green-400">
              <CheckCircle className="w-10 h-10" />
            </div>
            <h3 className="text-lg font-medium text-navy-300 mb-2">No gaps detected</h3>
            <p className="text-navy-500 text-sm mb-6">
              All previous topics appear to be resolved or have no pending commitments.
            </p>
          </div>
        ) : (
          <>
            <div className="mb-6 p-4 rounded-lg bg-amber-900/20 border border-amber-800">
              <div className="flex items-center gap-3">
                <AlertTriangle className="w-6 h-6 text-amber-400" />
                <div>
                  <p className="text-amber-300 font-medium">{alerts.length} potential gap{alerts.length !== 1 ? "s" : ""} detected</p>
                  <p className="text-amber-500 text-sm">Review these items before your next meeting</p>
                </div>
              </div>
            </div>

            <div className="space-y-4">
              {alerts.map((alert: any, index: number) => (
                <div
                  key={index}
                  className={`p-4 rounded-lg border transition-colors ${
                    alert.severity === "high"
                      ? "bg-red-900/20 border-red-800"
                      : alert.severity === "medium"
                      ? "bg-amber-900/20 border-amber-800"
                      : "bg-blue-900/20 border-blue-800"
                  }`}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                          alert.severity === "high"
                            ? "bg-red-900/30 text-red-400"
                            : alert.severity === "medium"
                            ? "bg-amber-900/30 text-amber-400"
                            : "bg-blue-900/30 text-blue-400"
                        }`}>
                          {alert.severity?.toUpperCase() || "MEDIUM"}
                        </span>
                        {alert.in_agenda === false && (
                          <span className="px-2 py-0.5 rounded text-xs font-medium bg-red-900/30 text-red-400">
                            NOT IN AGENDA
                          </span>
                        )}
                      </div>
                      <h4 className="text-navy-200 font-medium mb-1">{alert.topic}</h4>
                      <p className="text-navy-400 text-sm mb-2">{alert.reason}</p>
                      <p className="text-emerald-400 text-sm font-medium">→ {alert.suggested_action}</p>
                    </div>
                    <div className="shrink-0 text-right text-xs text-navy-500">
                      <p>Source: {alert.source_meeting_title}</p>
                      <p>{new Date(alert.source_meeting_date).toLocaleDateString()}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}