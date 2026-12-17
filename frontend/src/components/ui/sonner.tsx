"use client"

import hotToast from "react-hot-toast"

export function toast(message: string, options?: { description?: string }) {
  const text = options?.description ? `${message}: ${options.description}` : message
  return hotToast(text)
}
