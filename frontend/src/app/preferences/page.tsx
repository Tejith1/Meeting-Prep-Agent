"use client"

import { useEffect, useState } from "react"
import { Settings, Brain, RefreshCw, Save, Trash2, Edit2 } from "lucide-react"
import { api } from "@/lib/api"
import { Button } from "@/components/ui/button"

const PREFERENCE_DEFAULTS: Record<string, { label: string; type: string; options?: string[]; default: any }> = {
  briefing_length: { label: "Briefing Length", type: "select", options: ["concise", "standard", "detailed"], default: "standard" },
  briefing_format: { label: "Briefing Format", type: "select", options: ["bullet_points", "narrative", "structured"], default: "structured" },
  preferred_tone: { label: "Preferred Tone", type: "select", options: ["formal", "casual", "friendly", "executive"], default: "professional" },
  agenda_format: { label: "Agenda Format", type: "select", options: ["numbered", "bulleted", "categorized"], default: "numbered" },
  include_unresolved: { label: "Include Unresolved Topics", type: "boolean", default: true },
  include_commitments: { label: "Include Commitments", type: "boolean", default: true },
  include_decisions: { label: "Include Decisions", type: "boolean", default: true },
  preparation_time_hours: { label: "Preparation Time (hours)", type: "number", default: 24 },
  focus_areas: { label: "Focus Areas (comma-separated)", type: "text", default: "" },
}

export default function PreferencesPage() {
  const [preferences, setPreferences] = useState<Record<string, any>>({})
  const [suggestions, setSuggestions] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState<string | null>(null)

  useEffect(() => {
    loadPreferences()
    loadSuggestions()
  }, [])

  const loadPreferences = async () => {
    try {
      const res = await api.listPreferences()
      if (res.ok) {
        const data = await res.json()
        const prefs: Record<string, any> = {}
        data.forEach((p: any) => {
          prefs[p.preference_key] = p.preference_value
        })
        setPreferences(prefs)
      }
    } catch (e) {
      console.error("Failed to load preferences", e)
    } finally {
      setLoading(false)
    }
  }

  const loadSuggestions = async () => {
    try {
      const res = await api.getPreferenceSuggestions()
      if (res.ok) {
        const data = await res.json()
        setSuggestions(data.suggestions || [])
      }
    } catch (e) {
      console.error("Failed to load suggestions", e)
    }
  }

  const handleSave = async (key: string) => {
    setSaving(key)
    try {
      const res = await api.createPreference({
        preference_key: key,
        preference_value: preferences[key] || PREFERENCE_DEFAULTS[key]?.default,
        source: "manual",
        confidence: 1.0,
        user_verified: true,
      })
      if (!res.ok) throw new Error("Failed to save")
    } catch (e) {
      alert(`Failed to save ${key}`)
    } finally {
      setSaving(null)
    }
  }

  const handleDelete = async (key: string) => {
    if (!confirm(`Delete ${key} preference?`)) return
    try {
      // Find the preference ID
      const res = await api.listPreferences()
      if (res.ok) {
        const data = await res.json()
        const pref = data.find((p: any) => p.preference_key === key)
        if (pref) {
          await api.deletePreference(pref.id)
          setPreferences(prev => {
            const next = { ...prev }
            delete next[key]
            return next
          })
        }
      }
    } catch (e) {
      alert("Failed to delete preference")
    }
  }

  const handleChange = (key: string, value: any) => {
    setPreferences(prev => ({ ...prev, [key]: value }))
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-accent-400"></div>
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-50 flex items-center gap-2">
            <Settings className="w-6 h-6" /> Meeting Preferences
          </h2>
          <p className="text-navy-400 text-sm mt-1">Configure how MeetMind prepares briefings and agendas for you</p>
        </div>
        <Button
          onClick={() => { loadSuggestions(); loadPreferences() }}
          disabled={loading}
          variant="outline"
        >
          <RefreshCw className="mr-2 w-4 h-4" /> Refresh
        </Button>
      </div>

      {/* Suggestions */}
      {suggestions.length > 0 && (
        <div className="card border-amber-800">
          <h3 className="text-lg font-semibold text-navy-300 mb-4 flex items-center gap-2">
            <Brain className="w-5 h-5 text-amber-400" /> AI Suggestions
          </h3>
          <p className="text-navy-500 text-sm mb-4">
            Based on your meeting history, MeetMind suggests these preferences:
          </p>
          <div className="space-y-2">
            {suggestions.map((s: any, i: number) => (
              <div key={i} className="p-3 rounded-lg bg-amber-900/20 border border-amber-800">
                <p className="text-sm font-medium text-amber-300">{s.title || s.type}</p>
                <p className="text-xs text-amber-500">{s.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Preferences */}
      <div className="card">
        <h3 className="text-lg font-semibold text-navy-300 mb-4">Your Preferences</h3>
        <div className="space-y-4">
          {Object.entries(PREFERENCE_DEFAULTS).map(([key, config]) => (
            <PreferenceField
              key={key}
              keyName={key}
              label={config.label}
              type={config.type}
              options={config.options}
              value={preferences[key] || config.default}
              onChange={(v: any) => handleChange(key, v)}
              onSave={() => handleSave(key)}
              onDelete={() => handleDelete(key)}
              saving={saving === key}
              hasValue={!!preferences[key]}
            />
          ))}
        </div>
      </div>
    </div>
  )
}

function PreferenceField({
  keyName, label, type, options, value, onChange, onSave, onDelete,
  saving, hasValue
}: any) {
  return (
    <div className="p-4 rounded-lg bg-navy-900 border border-navy-800">
      <div className="flex items-center justify-between mb-3">
        <label className="text-sm font-medium text-navy-200">{label}</label>
        <div className="flex items-center gap-2">
          {hasValue && (
            <Button size="sm" variant="outline" onClick={onDelete} className="text-red-400 border-red-600 hover:bg-red-600/10">
              <Trash2 className="w-4 h-4" />
            </Button>
          )}
          <Button
            size="sm"
            onClick={onSave}
            disabled={saving}
            className="bg-navy-600 hover:bg-navy-700"
          >
            {saving ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
          </Button>
        </div>
      </div>

      {type === "select" && (
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        >
          {options.map((opt: string) => (
            <option key={opt} value={opt}>{opt.replace("_", " ")}</option>
          ))}
        </select>
      )}

      {type === "boolean" && (
        <label className="flex items-center gap-3 cursor-pointer">
          <input
            type="checkbox"
            checked={value}
            onChange={(e) => onChange(e.target.checked)}
            className="rounded border-navy-600 bg-navy-950 text-accent-600 focus:ring-accent-500 focus:ring-1"
          />
          <span className="text-sm text-navy-300">Enabled</span>
        </label>
      )}

      {type === "number" && (
        <input
          type="number"
          value={value}
          onChange={(e) => onChange(parseInt(e.target.value) || 0)}
          min="1"
          max="168"
          className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      )}

      {type === "text" && (
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder="e.g., technical requirements, budget, timeline"
          className="w-full rounded-lg border border-navy-700 bg-navy-950 text-navy-50 focus:border-accent-500 focus:outline-none focus:ring-1 focus:ring-accent-500"
        />
      )}
    </div>
  )
}