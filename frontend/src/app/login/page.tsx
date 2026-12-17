"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { Mail, Lock, ArrowRight, ShieldCheck, Users } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

export default function LoginPage() {
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const router = useRouter()
  const { login, isLoggedIn, user, logout } = useAuth()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")
    setLoading(true)
    const result = await login(email, password)
    setLoading(false)
    if (!result.ok) {
      setError(result.error || "Login failed")
      return
    }
    router.push("/dashboard")
  }

  return (
    <div className="flex items-center justify-center min-h-screen bg-navy-950 p-4">
      <div className="max-w-md w-full bg-navy-900 border border-navy-800 rounded-xl shadow-2xl p-8">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-lg bg-navy-700 mb-4">
            <ShieldCheck className="w-6 h-6 text-accent-400" />
          </div>
          <h1 className="text-2xl font-bold text-navy-50">Welcome back</h1>
          <p className="text-navy-400 text-sm mt-2">Sign in to access your meeting memory</p>
        </div>

        {isLoggedIn && (
          <div className="mb-6 rounded-lg bg-emerald-500/10 border border-emerald-500/30 p-3 text-sm text-emerald-300 flex items-center justify-between gap-2">
            <span>Already logged in{user?.email ? ` as ${user.email}` : ""}.</span>
            <div className="flex items-center gap-2 shrink-0">
              <Link href="/dashboard" className="underline font-medium">Dashboard</Link>
              <button onClick={logout} className="text-red-300 underline font-medium">Logout</button>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Email address</label>
            <div className="relative">
              <Mail className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                required
              />
            </div>
          </div>

          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label className="block text-sm font-medium text-navy-300">Password</label>
            </div>
            <div className="relative">
              <Lock className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                required
              />
            </div>
          </div>

          {error && (
            <div className="rounded-lg bg-red-600/10 border border-red-500/30 px-3 py-2 text-sm text-red-300">
              {error}
            </div>
          )}

          <Button
            type="submit"
            className="w-full py-3 bg-navy-600 hover:bg-navy-700 text-white font-medium disabled:opacity-50"
            disabled={loading}
          >
            {loading && <ArrowRight className="w-4 h-4 mr-2 animate-spin" />}
            Sign in
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-navy-400">
          Don&apos;t have an account?{" "}
          <Link href="/register" className="text-accent-400 hover:text-accent-300 font-medium">
            Create an account
          </Link>
        </p>

        <div className="mt-8 pt-6 border-t border-navy-800 text-center">
          <p className="text-xs text-navy-500 uppercase tracking-wider mb-3">Or continue with</p>
          <div className="flex justify-center gap-3">
            <button
              type="button"
              className="flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-lg border border-navy-700 bg-navy-800 text-navy-300 hover:bg-navy-700 transition-colors"
            >
              <Users className="w-4 h-4" />
              <span className="text-xs font-medium">Continue with Google</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
