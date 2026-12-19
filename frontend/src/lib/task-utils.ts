export const TASK_TYPES = [
  "assigned",
  "discussed",
  "milestone",
] as const

export const TASK_CATEGORIES = [
  "engineering",
  "follow_up",
  "client_comms",
  "research",
  "review",
  "design",
  "scheduling",
  "documentation",
  "decision_needed",
  "other",
] as const

export const TASK_STATUSES = [
  "pending",
  "in_progress",
  "blocked",
  "review",
  "completed",
  "cancelled",
] as const

export function taskTypeMeta(taskType?: string) {
  switch ((taskType || "assigned").toLowerCase()) {
    case "milestone":
      return {
        label: "Milestone",
        badgeClass: "bg-fuchsia-900/40 text-fuchsia-300 border-fuchsia-600/50",
        accent: "border-fuchsia-700/60",
      }
    case "discussed":
      return {
        label: "Discussed Task",
        badgeClass: "bg-sky-900/40 text-sky-300 border-sky-600/50",
        accent: "border-sky-700/60",
      }
    default:
      return {
        label: "Assigned Task",
        badgeClass: "bg-emerald-900/40 text-emerald-300 border-emerald-600/50",
        accent: "border-emerald-700/60",
      }
  }
}

export function categoryBadgeClass(cat?: string) {
  switch (cat) {
    case "engineering": return "bg-indigo-900/40 text-indigo-300 border-indigo-700/50"
    case "follow_up": return "bg-amber-900/40 text-amber-300 border-amber-700/50"
    case "client_comms": return "bg-cyan-900/40 text-cyan-300 border-cyan-700/50"
    case "research": return "bg-purple-900/40 text-purple-300 border-purple-700/50"
    case "review": return "bg-pink-900/40 text-pink-300 border-pink-700/50"
    case "design": return "bg-fuchsia-900/40 text-fuchsia-300 border-fuchsia-700/50"
    case "scheduling": return "bg-sky-900/40 text-sky-300 border-sky-700/50"
    case "documentation": return "bg-teal-900/40 text-teal-300 border-teal-700/50"
    case "decision_needed": return "bg-rose-900/40 text-rose-300 border-rose-700/50"
    default: return "bg-navy-800 text-navy-300 border-navy-700"
  }
}
