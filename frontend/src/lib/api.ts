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
  return fetch(`${API_URL}${path}`, { ...options, headers })
}

export const api = {
  // Auth
  register: (email: string, password: string, full_name?: string) =>
    request('/api/auth/register', { method: 'POST', body: JSON.stringify({ email, password, full_name }) }),
  login: (email: string, password: string) =>
    request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),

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
  uploadTranscript: (meetingId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    const token = localStorage.getItem('token')
    return fetch(`${API_URL}/api/meetings/${meetingId}/upload`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    })
  },
  getTranscriptText: (meetingId: string) =>
    request(`/api/meetings/${meetingId}/transcript/text`),
  generateSummary: (meetingId: string) =>
    request(`/api/meetings/${meetingId}/summarize`, { method: 'POST' }),
  getSummary: (meetingId: string) => request(`/api/meetings/${meetingId}/summary`),

  // Dashboard
  getDashboardStats: () => request('/api/dashboard/stats'),

  // Memory
  searchMemory: (data: any) =>
    request('/api/memory/search', { method: 'POST', body: JSON.stringify(data) }),
  getMeetingMemory: (meetingId: string) =>
    request(`/api/memory/meeting/${meetingId}`),

  // Assistant
  chat: (data: any) =>
    request('/api/assistant/chat', { method: 'POST', body: JSON.stringify(data) }),
  getConversations: () => request('/api/assistant/conversations'),
  getConversation: (id: string) => request(`/api/assistant/conversations/${id}`),
  deleteConversation: (id: string) =>
    request(`/api/assistant/conversations/${id}`, { method: 'DELETE' }),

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