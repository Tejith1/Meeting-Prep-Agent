"use client"

import * as React from "react"
import hotToast from "react-hot-toast"

export function ToastProvider({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}

export function useToast() {
  return {
    toast: (props: { title?: string; description?: string }) =>
      hotToast(props.description ? `${props.title ?? ""} - ${props.description}` : (props.title ?? "")),
  }
}

export function ToastAction({ children }: { children?: React.ReactNode }) {
  return <>{children}</>
}
