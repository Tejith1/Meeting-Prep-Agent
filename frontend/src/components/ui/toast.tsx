"use client"

import * as React from "react"
import { ToastAction, ToastProvider as PrimitiveToastProvider } from "@/components/ui/toaster"
import { useToast as useToastPrimitive } from "@/components/ui/use-toast"

export function ToastProvider({ children }: { children: React.ReactNode }) {
  return (
    <PrimitiveToastProvider>
      {children}
    </PrimitiveToastProvider>
  )
}

export function useToast() {
  return useToastPrimitive()
}

export { ToastAction }