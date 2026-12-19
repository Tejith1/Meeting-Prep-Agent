"use client"

import { useEffect, useRef, useState } from "react"
import Link from "next/link"
import { Search, User, Bell, LogIn, LogOut, CheckCheck, Calendar, MessageSquare, CheckSquare } from "lucide-react"
import { useRouter } from "next/navigation"
import { useAuth } from "@/context/auth-context"
import { api } from "@/lib/api"

interface AppNotification {
  id: string
  type: "meeting_invite" | "contact_message" | "task_assigned" | string
  title: string
  message: string
  link?: string | null
  sender_name?: string | null
  sender_email?: string | null
  is_read: boolean
  created_at: string
}

export function Navbar() {
  const router = useRouter()
  const { isLoggedIn, user, loading, logout } = useAuth()

  const [open, setOpen] = useState(false)
  const [notifications, setNotifications] = useState<AppNotification[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [toastNotif, setToastNotif] = useState<AppNotification | null>(null)
  const dropdownRef = useRef<HTMLDivElement | null>(null)
  const seenIdsRef = useRef<Set<string>>(new Set())

  useEffect(() => {
    if (!isLoggedIn || !user?.id) {
      setNotifications([])
      setUnreadCount(0)
      return
    }

    // Request browser notification permission softly
    if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
      Notification.requestPermission().catch(() => {})
    }

    const showAlert = (n: AppNotification) => {
      if (seenIdsRef.current.has(n.id)) return
      seenIdsRef.current.add(n.id)
      setToastNotif(n)
      setTimeout(() => {
        setToastNotif((cur) => (cur?.id === n.id ? null : cur))
      }, 6000)
      if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "granted") {
        try {
          const browserNotif = new Notification(n.title, { body: n.message })
          browserNotif.onclick = () => {
            window.focus()
            if (n.link) router.push(n.link)
          }
        } catch {}
      }
    }

    const fetchNotifications = async (initial = false) => {
      try {
        const res = await api.getNotifications(false)
        if (!res.ok) return
        const data = await res.json()
        const list: AppNotification[] = Array.isArray(data.notifications) ? data.notifications : []
        if (initial) {
          list.forEach((n) => seenIdsRef.current.add(n.id))
        } else {
          list.filter((n) => !n.is_read && !seenIdsRef.current.has(n.id)).forEach(showAlert)
        }
        setNotifications(list)
        setUnreadCount(Number(data.unread_count || 0))
      } catch {}
    }

    fetchNotifications(true)
    const pollId = setInterval(() => fetchNotifications(false), 5000)

    // Real-time WebSocket push
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
    const wsUrl = apiBase.replace(/^http/, "ws") + `/ws/notifications/${user.id}`
    let ws: WebSocket | null = null
    try {
      ws = new WebSocket(wsUrl)
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data)
          if (msg?.type === "notification" && msg.notification) {
            const n: AppNotification = msg.notification
            setNotifications((prev) => [n, ...prev.filter((x) => x.id !== n.id)])
            setUnreadCount((c) => c + 1)
            showAlert(n)
          }
        } catch {}
      }
    } catch {}

    return () => {
      clearInterval(pollId)
      if (ws) try { ws.close() } catch {}
    }
  }, [isLoggedIn, user?.id, router])

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener("mousedown", handleOutside)
    return () => document.removeEventListener("mousedown", handleOutside)
  }, [])

  async function handleNotifClick(n: AppNotification) {
    if (!n.is_read) {
      await api.markNotificationRead(n.id).catch(() => {})
      setNotifications((prev) => prev.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)))
      setUnreadCount((c) => Math.max(0, c - 1))
    }
    setOpen(false)
    if (n.link) router.push(n.link)
  }

  async function handleMarkAllRead() {
    await api.markAllNotificationsRead().catch(() => {})
    setNotifications((prev) => prev.map((x) => ({ ...x, is_read: true })))
    setUnreadCount(0)
  }

  function renderIcon(type: string) {
    if (type === "meeting_invite") return <Calendar className="w-4 h-4 text-accent-400 shrink-0 mt-0.5" />
    if (type === "contact_message") return <MessageSquare className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
    if (type === "task_assigned") return <CheckSquare className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
    return <Bell className="w-4 h-4 text-navy-400 shrink-0 mt-0.5" />
  }

  return (
    <>
      <header className="h-16 border-b border-navy-800 bg-navy-900/80 backdrop-blur-md sticky top-0 z-20 flex items-center justify-between px-4 shrink-0">
        <div className="flex-1 flex items-center justify-between max-w-5xl mx-auto">
          <Link href="/dashboard" className="text-lg font-bold text-navy-50 flex items-center gap-2">
            MeetMind
          </Link>
          <div className="relative w-64 lg:w-80 hidden lg:block">
            <Search className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
            <input
              type="text"
              placeholder="Search contacts, meetings, memories..."
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-navy-700 bg-navy-950/50 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500 text-sm"
            />
          </div>
          <div className="flex items-center gap-3">
            {!loading && (
              isLoggedIn ? (
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    <span className="w-2 h-2 rounded-full bg-emerald-400" />
                    <span className="hidden sm:inline">
                      {user?.full_name || user?.email || "Logged in"}
                    </span>
                    <span className="sm:hidden">Logged in</span>
                  </span>
                  <button
                    onClick={() => router.push("/contacts")}
                    className="flex items-center gap-2 px-3 py-2 rounded-lg border border-navy-600 bg-navy-800 text-navy-100 hover:bg-navy-700 transition-colors"
                  >
                    <User className="w-4 h-4" />
                    <span className="hidden md:block text-sm font-medium">Contacts</span>
                  </button>
                  <button
                    onClick={logout}
                    className="flex items-center gap-1.5 px-3 py-2 rounded-lg border border-red-500/30 bg-red-600/10 text-red-300 hover:bg-red-600/20 transition-colors text-sm font-medium"
                  >
                    <LogOut className="w-4 h-4" />
                    <span className="hidden sm:inline">Logout</span>
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    <span className="w-2 h-2 rounded-full bg-amber-400" />
                    Logged out
                  </span>
                  <Link
                    href="/login"
                    className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-navy-700 hover:bg-navy-600 text-navy-50 transition-colors text-sm font-medium"
                  >
                    <LogIn className="w-4 h-4" />
                    Login
                  </Link>
                </div>
              )
            )}

            {/* Notification Bell Dropdown */}
            <div className="relative" ref={dropdownRef}>
              <button
                onClick={() => setOpen((v) => !v)}
                className="relative p-2 text-navy-300 hover:text-white transition-colors rounded-lg hover:bg-navy-800"
                aria-label="Notifications"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 min-w-[16px] h-4 px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                )}
              </button>

              {open && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-xl border border-navy-700 bg-navy-900 shadow-2xl overflow-hidden z-50">
                  <div className="flex items-center justify-between px-4 py-3 border-b border-navy-800">
                    <span className="text-sm font-semibold text-navy-50">
                      Notifications {unreadCount > 0 && `(${unreadCount})`}
                    </span>
                    {unreadCount > 0 && (
                      <button
                        onClick={handleMarkAllRead}
                        className="text-xs text-accent-400 hover:text-accent-300 flex items-center gap-1"
                      >
                        <CheckCheck className="w-3.5 h-3.5" /> Mark all read
                      </button>
                    )}
                  </div>
                  <div className="max-h-96 overflow-y-auto divide-y divide-navy-800">
                    {notifications.length === 0 ? (
                      <div className="p-6 text-center text-sm text-navy-400">
                        No notifications yet. Meeting invites, forwarded contact messages, and assigned tasks appear here.
                      </div>
                    ) : (
                      notifications.map((n) => (
                        <button
                          key={n.id}
                          onClick={() => handleNotifClick(n)}
                          className={`w-full text-left px-4 py-3 flex gap-3 hover:bg-navy-800/70 transition-colors ${
                            !n.is_read ? "bg-accent-950/20" : ""
                          }`}
                        >
                          {renderIcon(n.type)}
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center justify-between gap-2">
                              <p className={`text-xs font-semibold truncate ${!n.is_read ? "text-navy-50" : "text-navy-300"}`}>
                                {n.title}
                              </p>
                              {!n.is_read && <span className="w-2 h-2 rounded-full bg-accent-400 shrink-0" />}
                            </div>
                            <p className="text-xs text-navy-400 mt-0.5 whitespace-pre-line line-clamp-3">
                              {n.message}
                            </p>
                            <p className="text-[10px] text-navy-500 mt-1">
                              {n.sender_name ? `From ${n.sender_name} · ` : ""}
                              {new Date(n.created_at).toLocaleString()}
                            </p>
                          </div>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Live Toast Alert for incoming invites/messages/tasks */}
      {toastNotif && (
        <div
          onClick={() => handleNotifClick(toastNotif)}
          className="fixed bottom-5 right-5 z-50 max-w-sm cursor-pointer rounded-xl border border-accent-600/60 bg-navy-900 p-4 shadow-2xl flex gap-3 hover:border-accent-400 transition-colors"
        >
          {renderIcon(toastNotif.type)}
          <div className="min-w-0">
            <p className="text-sm font-semibold text-navy-50">{toastNotif.title}</p>
            <p className="text-xs text-navy-300 mt-0.5 line-clamp-3 whitespace-pre-line">{toastNotif.message}</p>
          </div>
        </div>
      )}
    </>
  )
}
