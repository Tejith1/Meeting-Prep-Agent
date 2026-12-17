"use client"

import { useEffect, useState } from "react"
import { FileText, Upload, Search } from "lucide-react"
import Link from "next/link"
import { Button } from "@/components/ui/button"

export default function TranscriptsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-50">Transcripts</h1>
          <p className="text-navy-400 mt-1">Manage uploaded meeting transcripts</p>
        </div>
        <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white">
          <Link href="/meetings/new">
            <Upload className="mr-2 w-4 h-4" /> Upload New Transcript
          </Link>
        </Button>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-navy-500" />
        <input
          type="text"
          placeholder="Search transcripts..."
          className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-navy-700 bg-navy-950 text-navy-50 placeholder-navy-400 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      </div>

      <div className="card text-center py-20">
        <div className="w-24 h-24 rounded-full bg-navy-800/30 flex items-center justify-center mx-auto mb-6 text-navy-600">
          <FileText className="w-10 h-10" />
        </div>
        <h3 className="text-lg font-medium text-navy-300 mb-2">No transcripts yet</h3>
        <p className="text-navy-500 text-sm mb-6 max-w-xs mx-auto">
          Upload transcripts from your meetings to begin processing them with AI.
        </p>
        <Button asChild className="bg-navy-600 hover:bg-navy-700 text-white px-6 py-3">
          <Link href="/meetings/new">
            <Upload className="mr-2 w-4 h-4" /> Upload Transcript
          </Link>
        </Button>
      </div>
    </div>
  )
}