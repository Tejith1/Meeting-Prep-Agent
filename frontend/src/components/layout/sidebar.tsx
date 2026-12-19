"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  LayoutDashboard,
  Users,
  Calendar,
  FileText,
  Brain,
  CheckSquare,
  LogOut,
  LogIn,
  Menu,
} from "lucide-react"
import { useAuth } from "@/context/auth-context"

const navigation = [
  { name: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { name: "Contacts", href: "/contacts", icon: Users },
  { name: "Meetings", href: "/meetings", icon: Calendar },
  { name: "Tasks", href: "/tasks", icon: CheckSquare },
  { name: "Transcripts", href: "/transcripts", icon: FileText },
  { name: "Memory", href: "/memory", icon: Brain },
]

export function Sidebar() {
  const pathname = usePathname()
  const { isLoggedIn, user, loading, logout } = useAuth()

  return (
    <aside className="fixed lg:relative lg:w-64 bg-navy-900 border-r border-navy-800 flex flex-col z-20">
      <div className="flex items-center justify-between h-16 px-4 border-b border-navy-800 shrink-0">
        <span className="flex-1 text-xl font-bold tracking-tight text-navy-50">MeetMind</span>
        <button className="lg:hidden p-2 text-navy-300 hover:text-white" aria-label="Toggle sidebar">
          <Menu className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-1">
        {navigation.map((item) => {
          const isActive = pathname === item.href
          const Icon = item.icon
          return (
            <Link
              key={item.name}
              href={item.href}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg transition-colors ${
                isActive
                  ? "bg-navy-700 text-navy-50"
                  : "text-navy-300 hover:bg-navy-800/50 hover:text-white"
              }`}
            >
              <Icon className={`w-5 h-5 ${isActive ? "text-accent-400" : "text-navy-500"}`} />
              <span className="text-sm font-medium">{item.name}</span>
            </Link>
          )
        })}
      </nav>

      <div className="p-3 border-t border-navy-800 shrink-0 space-y-2">
        {!loading && (
          isLoggedIn ? (
            <>
              {user?.email && (
                <div className="px-3 py-1.5 text-xs text-navy-400 truncate">
                  Signed in as <span className="text-navy-200 font-medium">{user.email}</span>
                </div>
              )}
              <button
                className="w-full flex items-center gap-2 px-3 py-2 text-sm font-medium text-red-300 hover:bg-red-600/20 rounded-lg transition-colors"
                onClick={logout}
              >
                <LogOut className="w-4 h-4" />
                Logout
              </button>
            </>
          ) : (
            <Link
              href="/login"
              className="w-full flex items-center gap-2 px-3 py-2 text-sm font-medium text-accent-300 hover:bg-navy-800 rounded-lg transition-colors"
            >
              <LogIn className="w-4 h-4" />
              Login
            </Link>
          )
        )}
      </div>
    </aside>
  )
}
