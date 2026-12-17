"use client"

import Link from "next/link"
import { Search, User, Bell, LogIn, LogOut } from "lucide-react"
import { useRouter } from "next/navigation"
import { useAuth } from "@/context/auth-context"

export function Navbar() {
  const router = useRouter()
  const { isLoggedIn, user, loading, logout } = useAuth()

  return (
    <header className="h-16 border-b border-navy-800 bg-navy-900/80 backdrop-blur-md sticky top-0 z-10 flex items-center justify-between px-4 shrink-0">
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
          <button className="p-2 text-navy-300 hover:text-white transition-colors" aria-label="Notifications">
            <Bell className="w-5 h-5" />
          </button>
        </div>
      </div>
    </header>
  )
}
