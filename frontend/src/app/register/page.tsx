"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { Mail, Lock, User, ArrowRight, ShieldCheck } from "lucide-react"
import { Button } from "@/components/ui/button"

export default function RegisterPage() {
  const [formData, setFormData] = useState({
    full_name: "",
    email: "",
    password: "",
    confirm_password: "",
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const router = useRouter()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")
    if (formData.password !== formData.confirm_password) {
      setError("Passwords do not match")
      return
    }
    setLoading(true)
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: formData.email,
          password: formData.password,
          full_name: formData.full_name,
        }),
      })
      if (!res.ok) {
        const err = await res.json()
        setError(err.detail || "Registration failed")
        return
      }
      router.push("/login")
    } catch {
      setError("An unexpected error occurred")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex items-center justify-center min-h-screen bg-navy-950 p-4">
      <div className="max-w-md w-full bg-navy-900 border border-navy-800 rounded-xl shadow-2xl p-8">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-lg bg-navy-700 mb-4">
            <ShieldCheck className="w-6 h-6 text-accent-400" />
          </div>
          <h1 className="text-2xl font-bold text-navy-50">Create account</h1>
          <p className="text-navy-400 text-sm mt-2">Start building your meeting memory</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Full name</label>
            <div className="relative">
              <User className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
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
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Email address</label>
            <div className="relative">
              <Mail className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
              <input
                type="email"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                placeholder="you@company.com"
                className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
              <input
                type="password"
                value={formData.password}
                onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                placeholder="••••••••"
                className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-300 mb-1.5">Confirm password</label>
            <div className="relative">
              <Lock className="absolute left-3 top-3 w-4 h-4 text-navy-500" />
              <input
                type="password"
                value={formData.confirm_password}
                onChange={(e) => setFormData({ ...formData, confirm_password: e.target.value })}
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
            {loading ? (
              <ArrowRight className="w-4 h-4 animate-spin" />
            ) : (
              <></>
            )}
            Create account
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-navy-400">
          Already have an account?{" "}
          <Link href="/login" className="text-accent-400 hover:text-accent-300 font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}