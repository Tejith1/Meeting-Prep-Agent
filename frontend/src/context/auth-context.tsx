"use client"

import React, { createContext, useCallback, useContext, useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { api } from "@/lib/api"

export type AuthUser = {
  id: string
  email: string
  full_name?: string | null
  avatar_url?: string | null
}

type AuthResult = {
  ok: boolean
  error?: string
}

type AuthContextValue = {
  user: AuthUser | null
  token: string | null
  isLoggedIn: boolean
  loading: boolean
  login: (email: string, password: string) => Promise<AuthResult>
  register: (email: string, password: string, fullName?: string) => Promise<AuthResult>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

function isTokenExpired(jwtToken: string): boolean {
  try {
    const payloadPart = jwtToken.split(".")[1]
    if (!payloadPart) return false
    const decoded = JSON.parse(atob(payloadPart.replace(/-/g, "+").replace(/_/g, "/")))
    if (typeof decoded.exp === "number") {
      return decoded.exp * 1000 <= Date.now()
    }
    return false
  } catch {
    return false
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const router = useRouter()

  const clearAuth = useCallback(() => {
    if (typeof window !== "undefined") {
      localStorage.removeItem("token")
      window.postMessage({ type: "MEETMIND_AUTH_LOGOUT" }, "*")
    }
    setToken(null)
    setUser(null)
  }, [])

  const refreshUser = useCallback(async () => {
    if (typeof window === "undefined") return
    const storedToken = localStorage.getItem("token")
    if (!storedToken || isTokenExpired(storedToken)) {
      clearAuth()
      setLoading(false)
      return
    }

    setToken(storedToken)
    window.postMessage({ type: "MEETMIND_AUTH_SYNC", token: storedToken }, "*")
    try {
      const res = await api.me()
      if (res.ok) {
        const meData: AuthUser = await res.json()
        setUser(meData)
      } else if (res.status === 401) {
        clearAuth()
      }
    } catch {
      // Keep stored token if backend is temporarily unreachable
    } finally {
      setLoading(false)
    }
  }, [clearAuth])

  useEffect(() => {
    refreshUser()
    const handleStorage = (e: StorageEvent) => {
      if (e.key === "token") {
        refreshUser()
      }
    }
    const handleUnauthorized = () => {
      clearAuth()
      router.push("/login")
    }
    window.addEventListener("storage", handleStorage)
    window.addEventListener("auth:unauthorized", handleUnauthorized)
    return () => {
      window.removeEventListener("storage", handleStorage)
      window.removeEventListener("auth:unauthorized", handleUnauthorized)
    }
  }, [refreshUser, clearAuth, router])

  const login = useCallback(async (email: string, password: string): Promise<AuthResult> => {
    try {
      const res = await api.login(email, password)
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        return { ok: false, error: err.detail || "Login failed" }
      }
      const data = await res.json()
      localStorage.setItem("token", data.access_token)
      window.postMessage({ type: "MEETMIND_AUTH_SYNC", token: data.access_token }, "*")
      setToken(data.access_token)

      const meRes = await api.me().catch(() => null)
      if (meRes && meRes.ok) {
        setUser(await meRes.json())
      } else {
        setUser({ id: "", email })
      }
      return { ok: true }
    } catch {
      return { ok: false, error: "An unexpected error occurred" }
    }
  }, [])

  const register = useCallback(
    async (email: string, password: string, fullName?: string): Promise<AuthResult> => {
      try {
        const res = await api.register(email, password, fullName)
        if (!res.ok) {
          const err = await res.json().catch(() => ({}))
          return { ok: false, error: err.detail || "Registration failed" }
        }
        const data = await res.json()
        if (data.access_token) {
          localStorage.setItem("token", data.access_token)
          window.postMessage({ type: "MEETMIND_AUTH_SYNC", token: data.access_token }, "*")
          setToken(data.access_token)
          const meRes = await api.me().catch(() => null)
          if (meRes && meRes.ok) {
            setUser(await meRes.json())
          } else {
            setUser({ id: "", email, full_name: fullName || null })
          }
        }
        return { ok: true }
      } catch {
        return { ok: false, error: "An unexpected error occurred" }
      }
    },
    []
  )

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } catch {
      // Ignore network errors on logout
    }
    clearAuth()
    router.push("/login")
  }, [clearAuth, router])

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoggedIn: Boolean(token),
        loading,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider")
  }
  return ctx
}
