"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { Mail, Building2, Briefcase, Phone, ArrowLeft, UserPlus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import { useAuth } from "@/context/auth-context"

export default function NewContactPage() {
  const [formData, setFormData] = useState({
    full_name: "",
    email: "",
    company: "",
    job_title: "",
    phone: "",
    notes: "",
  })
  const [loading, setLoading] = useState(false)
  const router = useRouter()
  const { isLoggedIn, loading: authLoading } = useAuth()

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
    }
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
      const payload = {
        full_name: formData.full_name.trim(),
        email: formData.email.trim() || undefined,
        company: formData.company.trim() || undefined,
        job_title: formData.job_title.trim() || undefined,
        phone: formData.phone.trim() || undefined,
        notes: formData.notes.trim() || undefined,
      }
      const res = await api.createContact(payload)
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        if (res.status === 401) {
          alert("Your session has expired. Please log in again.")
          router.push("/login")
          return
        }
        alert(err.detail || "Failed to create contact")
        return
      }
      router.push("/contacts")
    } catch {
      alert("Failed to create contact")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto py-8">
      <div className="mb-8 flex items-center gap-2">
        <Button asChild variant="outline" className="text-navy-300 hover:text-navy-100">
          <Link href="/contacts">
            <ArrowLeft className="w-4 h-4" /> Back to contacts
          </Link>
        </Button>
      </div>

      <div className="card">
        <h2 className="text-xl font-bold text-navy-50 mb-6">Add New Contact</h2>
        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid md:grid-cols-2 gap-5">
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Full name *</label>
              <div className="relative">
                <UserPlus className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
                <input
                  type="text"
                  value={formData.full_name}
                  onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
                  placeholder="John Doe"
                  className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                  required
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Email</label>
              <div className="relative">
                <Mail className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="john@company.com"
                  className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
              </div>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-5">
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Company</label>
              <div className="relative">
                <Building2 className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
                <input
                  type="text"
                  value={formData.company}
                  onChange={(e) => setFormData({ ...formData, company: e.target.value })}
                  placeholder="Acme Corp"
                  className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-navy-300 mb-1.5">Job title</label>
              <div className="relative">
                <Briefcase className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
                <input
                  type="text"
                  value={formData.job_title}
                  onChange={(e) => setFormData({ ...formData, job_title: e.target.value })}
                  placeholder="Product Manager"
                  className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Phone</label>
            <div className="relative">
              <Phone className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
              <input
                type="tel"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                placeholder="+1 (555) 000-0000"
                className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Notes</label>
            <textarea
              value={formData.notes}
              onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
              placeholder="Any additional notes about this contact..."
              rows={3}
              className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
            />
          </div>

          <Button type="submit" className="w-full bg-navy-600 hover:bg-navy-700 text-white font-medium py-3 disabled:opacity-50" disabled={loading}>
            {loading ? "Creating..." : "Create Contact"}
          </Button>
        </form>
      </div>
    </div>
  )
}