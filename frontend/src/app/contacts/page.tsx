"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { Search, UserPlus, Users, Trash2, Edit2 } from "lucide-react"
import Link from "next/link"
import { api, Contact } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function ContactsPage() {
  const [contacts, setContacts] = useState<Contact[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState("")
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)
  const [contactToDelete, setContactToDelete] = useState<string | null>(null)
  const { isLoggedIn, loading: authLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!authLoading && !isLoggedIn) {
      router.push("/login")
      return
    }
    if (isLoggedIn) {
      loadContacts()
    }
  }, [isLoggedIn, authLoading, search, router])

  async function loadContacts() {
    setLoading(true)
    try {
      const res = await api.getContacts({ search, limit: 100 })
      const data = await res.json()
      setContacts(res.ok && Array.isArray(data) ? data : [])
    } catch {
      setContacts([])
    } finally {
      setLoading(false)
    }
  }

  async function handleDelete(id: string) {
    try {
      await api.deleteContact(id)
      setContacts(contacts.filter((c) => c.id !== id))
      setShowDeleteConfirm(false)
      setContactToDelete(null)
    } catch (e) {
      alert("Failed to delete contact")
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
          <h1 className="text-2xl font-bold text-navy-50">Contacts</h1>
          <p className="text-navy-400 mt-1">Manage your relationship memory</p>
        </div>
        <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white">
          <Link href="/contacts/new">
            <UserPlus className="mr-2 w-4 h-4" /> Add Contact
          </Link>
        </Button>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search contacts by name, company, or email..."
          className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      </div>

      {!contacts.length ? (
        <div className="text-center py-16">
          <div className="w-16 h-16 rounded-full bg-navy-800/50 flex items-center justify-center mx-auto mb-4 text-navy-600">
            <Users className="w-8 h-8" />
          </div>
          <h3 className="text-lg font-medium text-navy-300 mb-2">No contacts yet</h3>
          <p className="text-navy-500 text-sm mb-6">
            {search ? "No contacts match your search" : "Start by adding your first contact"}
          </p>
          {!search && (
            <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white">
              <Link href="/contacts/new">
                <UserPlus className="mr-2 w-4 h-4" /> Add Contact
              </Link>
            </Button>
          )}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-navy-800 text-navy-400 text-xs uppercase tracking-wider">
                <th className="pb-3 font-medium">Name</th>
                <th className="pb-3 font-medium">Company</th>
                <th className="pb-3 font-medium">Email</th>
                <th className="pb-3 font-medium">Phone</th>
                <th className="pb-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {contacts.map((contact) => (
                <tr key={contact.id} className="border-b border-navy-800 hover:bg-navy-900/50 transition-colors group">
                  <td className="py-3">
                    <Link href={`/contacts/${contact.id}`} className="text-navy-200 font-medium hover:text-accent-400 transition-colors">
                      {contact.full_name}
                    </Link>
                  </td>
                  <td className="py-3 text-navy-400 text-sm">{contact.company || "—"}</td>
                  <td className="py-3 text-navy-400 text-sm">{contact.email || "—"}</td>
                  <td className="py-3 text-navy-400 text-sm">{contact.phone || "—"}</td>
                  <td className="py-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <Link href={`/contacts/${contact.id}`} className="p-2 text-navy-400 hover:text-accent-400 transition-colors" title="View">
                        <Edit2 className="w-4 h-4" />
                      </Link>
                      <button
                        onClick={() => { setContactToDelete(contact.id); setShowDeleteConfirm(true) }}
                        className="p-2 text-navy-400 hover:text-red-400 transition-colors" title="Delete"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showDeleteConfirm && contactToDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setShowDeleteConfirm(false)} />
          <div className="bg-navy-900 border border-navy-700 rounded-xl p-6 shadow-2xl w-full max-w-md">
            <h3 className="text-lg font-bold text-navy-50 mb-2">Delete contact?</h3>
            <p className="text-navy-400 text-sm mb-6">
              This will delete the contact and all associated meeting data. This action cannot be undone.
            </p>
            <div className="flex gap-3">
              <Button onClick={() => setShowDeleteConfirm(false)} variant="outline" className="flex-1">
                Cancel
              </Button>
              <Button onClick={() => handleDelete(contactToDelete!)} className="flex-1 bg-red-600 hover:bg-red-700 text-white">
                Delete
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}