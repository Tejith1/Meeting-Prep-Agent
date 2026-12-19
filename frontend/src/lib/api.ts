const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

async function request(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...options.headers as Record<string, string>,
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  const res = await fetch(`${API_URL}${path}`, { ...options, headers })
  if (res.status === 401 && typeof window !== 'undefined' && !path.startsWith('/api/auth/login') && !path.startsWith('/api/auth/register')) {
    localStorage.removeItem('token')
    window.dispatchEvent(new Event('auth:unauthorized'))
  }
  return res
}

export const api = {
  // Auth
  register: (email: string, password: string, full_name?: string) =>
    request('/api/auth/register', { method: 'POST', body: JSON.stringify({ email, password, full_name }) }),
  login: (email: string, password: string) =>
    request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  me: () => request('/api/auth/me'),

  // Contacts
  getContacts: (params?: { search?: string; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams(params as Record<string, string>).toString()
    return request(`/api/contacts?${qs}`)
  },
  createContact: (data: any) =>
    request('/api/contacts', { method: 'POST', body: JSON.stringify(data) }),
  getContact: (id: string) => request(`/api/contacts/${id}`),
  updateContact: (id: string, data: any) =>
    request(`/api/contacts/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteContact: (id: string) => request(`/api/contacts/${id}`, { method: 'DELETE' }),
  getContactTimeline: (id: string) => request(`/api/contacts/${id}/timeline`),
  getContactMemory: (id: string, query?: string) => {
    const qs = query ? `?query=${encodeURIComponent(query)}` : ''
    return request(`/api/contacts/${id}/memory${qs}`)
  },

  // Meetings
  getMeetings: (params?: { search?: string; status?: string; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams(params as Record<string, string>).toString()
    return request(`/api/meetings?${qs}`)
  },
  createMeeting: (data: any) =>
    request('/api/meetings', { method: 'POST', body: JSON.stringify(data) }),
  getMeeting: (id: string) => request(`/api/meetings/${id}`),
  updateMeeting: (id: string, data: any) =>
    request(`/api/meetings/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteMeeting: (id: string) => request(`/api/meetings/${id}`, { method: 'DELETE' }),
  uploadTranscript: (meetingId: string, file: File, autoProcess: boolean = true) => {
    const form = new FormData()
    form.append('file', file)
    const token = localStorage.getItem('token')
    return fetch(`${API_URL}/api/meetings/${meetingId}/upload?auto_process=${autoProcess}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    })
  },
  submitTranscriptText: (meetingId: string, raw_text: string, filename = 'call_transcript.txt', auto_process = true) =>
    request(`/api/meetings/${meetingId}/transcript`, {
      method: 'POST',
      body: JSON.stringify({ raw_text, filename, auto_process }),
    }),
  getTranscripts: (search?: string) => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : ''
    return request(`/api/transcripts${qs}`)
  },
  deleteTranscript: (transcriptId: string) =>
    request(`/api/transcripts/${transcriptId}`, { method: 'DELETE' }),
  getTranscriptText: (meetingId: string) =>
    request(`/api/meetings/${meetingId}/transcript/text`),
  getTranscript: (transcriptId: string) =>
    request(`/api/transcripts/${transcriptId}`),
  generateSummary: (meetingId: string) =>
    request(`/api/meetings/${meetingId}/summarize`, { method: 'POST' }),
  getSummary: (meetingId: string) => request(`/api/meetings/${meetingId}/summary`),
  processMeeting: (meetingId: string, jobType: string = "full_pipeline") =>
    request(`/api/meetings/${meetingId}/process`, { method: 'POST', body: JSON.stringify({ meeting_id: meetingId, job_type: jobType }) }),
  getProcessingStatus: (meetingId: string) =>
    request(`/api/meetings/${meetingId}/processing-status`),

  // Decisions
  getDecisions: (meetingId: string) =>
    request(`/api/meetings/${meetingId}/decisions`),
  reviewDecision: (decisionId: string, data: any) =>
    request(`/api/decisions/${decisionId}/review`, { method: 'POST', body: JSON.stringify(data) }),

  // Action Items / Classified Tasks / Schedule
  getAllActionItems: (params?: { status?: string; category?: string; task_type?: string; owner_id?: string; meeting_id?: string; search?: string }) => {
    const clean: Record<string, string> = {}
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') clean[k] = String(v)
      })
    }
    const qs = new URLSearchParams(clean).toString()
    return request(`/api/action-items${qs ? `?${qs}` : ''}`)
  },
  getTaskSchedule: (meetingId?: string, ownerId?: string) => {
    const clean: Record<string, string> = {}
    if (meetingId) clean.meeting_id = meetingId
    if (ownerId) clean.owner_id = ownerId
    const qs = new URLSearchParams(clean).toString()
    return request(`/api/action-items/schedule${qs ? `?${qs}` : ''}`)
  },
  getCarryoverTasks: (meetingId: string) =>
    request(`/api/action-items/carryover/${meetingId}`),
  getActionItems: (meetingId: string) =>
    request(`/api/action-items/meeting/${meetingId}`),
  createActionItem: (data: any) =>
    request('/api/action-items', { method: 'POST', body: JSON.stringify(data) }),
  updateActionItem: (id: string, data: any) =>
    request(`/api/action-items/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteActionItem: (id: string) =>
    request(`/api/action-items/${id}`, { method: 'DELETE' }),

  // Commitments
  getCommitments: (params?: { status?: string; contact_id?: string; meeting_id?: string; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams(params as Record<string, string>).toString()
    return request(`/api/commitments?${qs}`)
  },
  getCommitment: (id: string) => request(`/api/commitments/${id}`),
  getCommitmentHistory: (id: string) => request(`/api/commitments/${id}/history`),
  getCommitmentChanges: () => request('/api/commitments/changes'),
  updateCommitment: (id: string, data: any) =>
    request(`/api/commitments/${id}`, { method: 'PUT', body: JSON.stringify(data) }),

  // Follow-ups
  getFollowups: (meetingId?: string) =>
    request(`/api/followups${meetingId ? `?meeting_id=${encodeURIComponent(meetingId)}` : ''}`),
  generateFollowup: (meetingId: string) =>
    request('/api/followups/generate', { method: 'POST', body: JSON.stringify({ meeting_id: meetingId }) }),
  approveFollowup: (draftId: string) =>
    request(`/api/followups/${draftId}/approve`, { method: 'POST' }),

  // Gap Detector
  getContactGaps: (contactId: string, upcomingMeetingId?: string) => {
    const qs = upcomingMeetingId ? `?upcoming_meeting_id=${upcomingMeetingId}` : ''
    return request(`/api/contacts/${contactId}/gaps${qs}`)
  },

  // Personalization
  listPreferences: () => request('/api/preferences'),
  getPreferenceSuggestions: () => request('/api/preferences/suggestions'),
  createPreference: (data: any) =>
    request('/api/preferences', { method: 'POST', body: JSON.stringify(data) }),
  updatePreference: (id: string, data: any) =>
    request(`/api/preferences/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deletePreference: (id: string) =>
    request(`/api/preferences/${id}`, { method: 'DELETE' }),

  // Agenda
  generateAgenda: (meetingId: string, purpose?: string) =>
    request(`/api/meetings/${meetingId}/generate-agenda`, { method: 'POST', body: JSON.stringify({ meeting_id: meetingId, purpose }) }),
  getAgenda: (meetingId: string) => request(`/api/meetings/${meetingId}/agenda`),
  createAgendaItem: (agendaId: string, data: any) =>
    request(`/api/agenda-items/${agendaId}`, { method: 'POST', body: JSON.stringify(data) }),
  updateAgendaItem: (itemId: string, data: any) =>
    request(`/api/agenda-items/${itemId}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteAgendaItem: (itemId: string) =>
    request(`/api/agenda-items/${itemId}`, { method: 'DELETE' }),
  getAgendaById: (agendaId: string) => request(`/api/agendas/${agendaId}`),

  // Relationship Intelligence
  getContactInsights: (contactId: string) => request(`/api/contacts/${contactId}/insights`),
  getUnresolvedTopics: (contactId: string) => request(`/api/contacts/${contactId}/unresolved-topics`),

  // Change Detection
  getAllChanges: () => request('/api/commitments/changes'),
  getCommitmentTimeline: (commitmentId: string) => request(`/api/commitments/${commitmentId}/timeline`),

  // Weekly Reports
  listWeeklyReports: (limit: number = 20) => request(`/api/reports/weekly?limit=${limit}`),
  generateWeeklyReport: (periodStart: string, periodEnd: string) =>
    request('/api/reports/weekly/generate', { method: 'POST', body: JSON.stringify({ period_start: periodStart, period_end: periodEnd }) }),
  autoGenerateWeeklyReport: () =>
    request('/api/reports/weekly/auto-generate', { method: 'POST' }),
  getWeeklyReport: (reportId: string) => request(`/api/reports/weekly/${reportId}`),

  // Assistant
  chat: (data: any) =>
    request('/api/assistant/chat', { method: 'POST', body: JSON.stringify(data) }),
  getConversations: () => request('/api/assistant/conversations'),
  getConversation: (id: string) => request(`/api/assistant/conversations/${id}`),
  deleteConversation: (id: string) =>
    request(`/api/assistant/conversations/${id}`, { method: 'DELETE' }),

  // Dashboard
  getDashboardStats: () => request('/api/dashboard/stats'),

  // Memory
  searchMemory: (data: any) =>
    request('/api/memory/search', { method: 'POST', body: JSON.stringify(data) }),
  getMeetingMemory: (meetingId: string) =>
    request(`/api/memory/meeting/${meetingId}`),

  // Notifications & Contact Messages
  getNotifications: (unreadOnly = false) =>
    request(`/api/notifications${unreadOnly ? '?unread_only=true' : ''}`),
  markNotificationRead: (id: string) =>
    request(`/api/notifications/${id}/read`, { method: 'POST' }),
  markAllNotificationsRead: () =>
    request('/api/notifications/read-all', { method: 'POST' }),
  deleteNotification: (id: string) =>
    request(`/api/notifications/${id}`, { method: 'DELETE' }),
  getContactAccountStatus: (contactId: string) =>
    request(`/api/contacts/${contactId}/account-status`),
  getContactMessages: (contactId: string) =>
    request(`/api/contacts/${contactId}/messages`),
  sendContactMessage: (contactId: string, message: string, subject?: string) =>
    request(`/api/contacts/${contactId}/message`, {
      method: 'POST',
      body: JSON.stringify({ message, subject }),
    }),

  // Live capture status & stop
  getLiveCaptureStatus: () => request('/api/v1/live-capture/status'),
  getLiveCaptureTranscript: (sessionId: string) =>
    request(`/api/v1/live-capture/${sessionId}/transcript`),
  stopLiveCapture: (sessionId: string, body?: any) =>
    request(`/api/v1/live-capture/${sessionId}/stop`, {
      method: 'POST',
      body: JSON.stringify(body || { auto_process: true }),
    }),

  // Health
  health: () => request('/health'),
}

export type Contact = {
  id: string
  user_id: string
  full_name: string
  email: string | null
  company: string | null
  job_title: string | null
  phone: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export type Meeting = {
  id: string
  user_id: string
  title: string
  description: string | null
  meeting_date: string
  meeting_type: string | null
  status: string
  transcript_id: string | null
  summary_id: string | null
  created_at: string
  updated_at: string
}

export type MeetingSummary = {
  id: string
  meeting_id: string
  user_id: string
  overview: string | null
  detailed_summary: string | null
  topics: any[]
  decisions: string[]
  unresolved_questions: string[]
  key_takeaways: string[]
  participants_mentioned: string[]
  created_at: string
  updated_at: string
}

export type MemoryChunk = {
  id: string
  user_id: string
  meeting_id: string
  contact_id: string | null
  chunk_text: string
  source_type: string
  source_reference: string | null
  meeting_date: string
  chunk_sequence: number
  created_at: string
}

export type ChatResponse = {
  conversation_id: string
  response: string
  sources?: any[]
}