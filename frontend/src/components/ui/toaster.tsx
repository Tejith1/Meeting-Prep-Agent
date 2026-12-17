"use client"

import * as React from "react"
import { Toaster as HotToaster } from "react-hot-toast"
import { toast as sonnerToast } from "@/components/ui/sonner"

export type ToastProps = {
  title?: string
  description?: string
}

export type ToastActionElement = React.ReactElement

export function ToastProvider({ children }: { children: React.ReactNode }) {
  return (
    <>
      {children}
      <HotToaster position="bottom-right" />
    </>
  )
}

export function useToast() {
  return {
    toast: (props: { title?: string; description?: string }) =>
      sonnerToast(props.title ?? "", { description: props.description }),
  }
}
