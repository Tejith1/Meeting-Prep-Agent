"use client"

import * as React from "react"
import * as SonnerPrimitive from "sonner"
import { useToast as useSonner } from "sonner"

export { SonnerPrimitive }
export { useSonner }

export function toast(message: string, options?: { description?: string; action?: React.ReactNode }) {
  return SonnerPrimitive.toast(message, {
    description: options?.description,
    action: options?.action,
  })
}