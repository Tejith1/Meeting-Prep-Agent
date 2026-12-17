"use client"

import { useEffect, useState, useRef } from "react"
import { Send, RefreshCw, ChevronRight, Clock, User, Link2, Brain } from "lucide-react"
import { api, ChatResponse } from "@/lib/api"

const SUGGESTED_QUESTIONS = [
  "What have I discussed with Rahul so far?",
  "What decisions did we make in our last meeting?",
  "What topics have repeatedly come up?",
  "What information did Rahul share?",
  "What was the previous project deadline?",
  "Summarize all my interactions with Rahul.",
]

export default function AssistantPage() {
  const [messages, setMessages] = useState<{ role: "user" | "assistant"; content: string; sources?: any[] }[]>([])
  const [input, setInput] = useState("")
  const [loading, setLoading] = useState(false)
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [contactId, setContactId] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages])

  const sendMessage = async () => {
    if (!input.trim()) return

    const userMessage = { role: "user" as const, content: input }
    setMessages((prev) => [...prev, userMessage])
    setInput("")
    setLoading(true)

    try {
      const res = await api.chat({
        message: input,
        contact_id: contactId || undefined,
        conversation_id: conversationId || undefined,
      })
      const data: ChatResponse = await res.json()
      setConversationId(data.conversation_id)
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.response, sources: data.sources },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "I encountered an error. Please try again." },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleSuggested = (question: string) => {
    setInput(question)
    sendMessage()
  }

  return (
    <div className="flex flex-col h-full max-w-4xl mx-auto py-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-navy-50">AI Memory Assistant</h1>
          <p className="text-navy-400 text-sm mt-1">
            Ask questions about your meetings, contacts, and past conversations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-accent-500 animate-pulse" />
          <span className="text-xs font-medium text-accent-400">AI online</span>
        </div>
      </div>

      {/* Suggested questions */}
      <div className="mb-6 flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            onClick={() => handleSuggested(q)}
            className="px-4 py-2 rounded-lg border border-navy-700 bg-navy-900 text-navy-300 text-sm hover:bg-navy-800 hover:text-navy-100 hover:border-navy-500 transition-colors"
          >
            <Clock className="w-3 h-3 mr-2 text-navy-600" />
            {q}
          </button>
        ))}
      </div>

      {/* Contact filter */}
      <div className="mb-4">
        <label className="block text-xs font-medium text-navy-400 uppercase mb-2">Filter by contact</label>
        <div className="flex gap-2">
          <button
            onClick={() => setContactId(null)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              !contactId
                ? "bg-accent-600 text-navy-50"
                : "bg-navy-800 border border-navy-700 text-navy-300 hover:bg-navy-700"
            }`}
          >
            All contacts
          </button>
          <div className="relative flex-1">
            <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
            <input
              type="text"
              placeholder="Contact ID..."
              value={contactId || ""}
              onChange={(e) => setContactId(e.target.value || null)}
              className="w-full pl-9 pr-4 py-2 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
            />
          </div>
        </div>
      </div>

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto border border-navy-800 rounded-xl bg-navy-900/50 p-4 mb-6 space-y-6">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-48 text-navy-500">
            <Brain className="w-12 h-12 mb-3 opacity-50" />
            <p className="text-sm">Start a conversation with your AI assistant</p>
            <p className="text-xs text-navy-600 mt-1">Ask about your meetings, contacts, and past decisions</p>
          </div>
        )}
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex flex-col gap-2 ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div className={`max-w-[85%] ${
              msg.role === "user" ? "bg-navy-700 text-navy-50" : "bg-navy-800 text-navy-200"
            } rounded-xl p-4 shadow-lg border ${
              msg.role === "user" ? "border-navy-600" : "border-navy-700"
            }`}
          >
            {msg.content}
          </div>
            {msg.role === "assistant" && msg.sources && msg.sources.length > 0 && (
              <div className="mt-2 p-3 rounded-lg bg-navy-950/50 border border-navy-800/50">
                <p className="text-xs font-medium text-navy-500 mb-2">Sources:</p>
                <div className="space-y-2">
                  {msg.sources.map((s: any, idx: number) => (
                    <div key={idx} className="p-2 rounded bg-navy-900 border border-navy-800">
                      <div className="flex items-center gap-1 text-xs text-navy-400 mb-1">
                        <Link2 className="w-3 h-3" />
                        <span className="font-medium">{s.meeting_title}</span>
                        <span className="opacity-50">• {new Date(s.meeting_date).toLocaleDateString()}</span>
                      </div>
                      <p className="text-xs text-navy-300 italic">{s.excerpt}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <div className="border-t border-navy-800 pt-4">
        <div className="relative flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendMessage()}
            placeholder="Ask about your meetings, contacts, decisions..."
            className="w-full pl-4 pr-16 py-3 rounded-xl border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500 disabled:opacity-50"
            disabled={loading}
          />
          <button
            onClick={sendMessage}
            disabled={loading || !input.trim()}
            className="absolute right-2 top-2 bg-navy-600 hover:bg-navy-700 text-white p-2 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Send className="w-4 h-4" />
          </button>
          {loading && (
            <div className="absolute right-8 top-1/2 -translate-y-1/2">
              <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}