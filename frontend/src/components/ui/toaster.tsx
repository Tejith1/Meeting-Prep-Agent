"use client"

import * as React from "react"
import { ToastProvider as PrimitivetToastProvider, ToastActionElement, ToastProps } from "@/components/ui/use-toast"
import { Toast as ToastPrimitive } from "@/components/ui/sonner"

export { ToastActionElement, ToastProps }

export function ToastProvider(props: React.ComponentPropsWithoutRef<typeof PrimitivetToastProvider>) {
  return <PrimitivetToastProvider {...props} />
}

export { ToastActionElement as ToastAction }

import { toast as sonnerToast } from "@/components/ui/sonner"

export function useToast() {
  return {
    toast: (props: { title?: string; description?: string; action?: React.ReactNode }) =>
      sonnerToast(props.title ?? "", {
        description: props.description,
        action: props.action,
      }),
  }
}