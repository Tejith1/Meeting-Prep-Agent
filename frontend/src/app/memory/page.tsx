"use client"

import { useEffect, useState } from "react"
import { Brain, Search, Filter, Clock } from "lucide-react"
import Link from "next/link"
import { api, MemoryChunk } from "@/lib/api"
import { Button } from "@/components/ui/button"

export default function MemoryPage() {
  const [results, setResults] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [query, setQuery] = useState("")
  const [contactId, setContactId] = useState<string | null>(null)

  async function handleSearch() {
    if (!query.trim()) return
    setLoading(true)
    try {
      const res = await api.searchMemory({
        query,
        contact_id: contactId || undefined,
        limit: 20,
      })
      const data = await res.json()
      setResults(data)
    } catch {
      setResults([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-50">Memory</h1>
          <p className="text-navy-400 mt-1">Search your persistent relationship memory</p>
        </div>
        <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3">
          <Link href="/assistant">
            <Clock className="mr-2 w-4 h-4" /> Ask AI Assistant
          </Link>
        </Button>
      </div>

      <div className="card p-0">
        <div className="p-6 border-b border-navy-800">
          <div className="flex flex-col md:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                placeholder="Search your meeting memory..."
                className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
              />
            </div>
            <input
              type="text"
              placeholder="Contact ID (optional)"
              value={contactId || ""}
              onChange={(e) => setContactId(e.target.value || null)}
              className="w-full md:w-48 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
            />
            <Button onClick={handleSearch} disabled={loading} className="px-6">
              {loading ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <Brain className="w-4 h-4" />
              )}
            </Button>
          </div>
        </div>

        <div className="p-6">
          {!results.length && !loading ? (
            <div className="text-center py-12">
              <div className="w-16 h-16 rounded-full bg-navy-800/50 flex items-center justify-center mx-auto mb-4 text-navy-600">
                <Brain className="w-8 h-8" />
              </div>
              <h3 className="text-lg font-medium text-navy-300 mb-2">No memory results</h3>
              <p className="text-navy-500 text-sm mb-6">
                Search for topics, decisions, or conversations from your meetings.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {results.map((r: any, i: number) => (
                <div key={i} className="p-4 rounded-lg bg-navy-900 border border-navy-800">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-medium text-accent-400 bg-accent-900/30 px-2 py-0.5 rounded">
                      Source {i + 1}
                    </span>
                    <span className="text-xs text-navy-500">
                      {new Date(r.chunk.meeting_date).toLocaleDateString()}
                    </span>
                  </div>
                  <p className="text-navy-200 text-sm mb-2">{r.chunk.chunk_text}</p>
                  <div className="flex items-center gap-2 text-xs text-navy-500">
                    <span className="font-medium">{r.chunk.source_type}</span>
                    <span className="text-navy-600">•</span>
                    <span>Similarity: {(r.similarity * 100).toFixed(0)}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}