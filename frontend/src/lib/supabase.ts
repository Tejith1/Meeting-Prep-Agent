import { createClient } from '@supabase/supabase-js'

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!

export const supabase = createClient(supabaseUrl, supabaseAnonKey)

export type Database = {
  public: {
    Tables: {
      users: {
        Row: { id: string; email: string; full_name: string | null; avatar_url: string | null; role: string; created_at: string; updated_at: string }
        Insert: { id?: string; email: string; full_name?: string | null; avatar_url?: string | null; role?: string; created_at?: string; updated_at?: string }
        Update: { id?: string; email?: string; full_name?: string | null; avatar_url?: string | null; role?: string; created_at?: string; updated_at?: string }
      }
      contacts: {
        Row: { id: string; user_id: string; full_name: string; email: string | null; company: string | null; job_title: string | null; phone: string | null; notes: string | null; created_at: string; updated_at: string }
        Insert: { id?: string; user_id: string; full_name: string; email?: string | null; company?: string | null; job_title?: string | null; phone?: string | null; notes?: string | null; created_at?: string; updated_at?: string }
        Update: { id?: string; user_id?: string; full_name?: string; email?: string | null; company?: string | null; job_title?: string | null; phone?: string | null; notes?: string | null; created_at?: string; updated_at?: string }
      }
      meetings: {
        Row: { id: string; user_id: string; title: string; description: string | null; meeting_date: string; meeting_type: string | null; status: string; transcript_id: string | null; summary_id: string | null; created_at: string; updated_at: string }
        Insert: { id?: string; user_id: string; title: string; description?: string | null; meeting_date: string; meeting_type?: string | null; status?: string; transcript_id?: string | null; summary_id?: string | null; created_at?: string; updated_at?: string }
        Update: { id?: string; user_id?: string; title?: string; description?: string | null; meeting_date?: string; meeting_type?: string | null; status?: string; transcript_id?: string | null; summary_id?: string | null; created_at?: string; updated_at?: string }
      }
      meeting_participants: {
        Row: { id: string; meeting_id: string; contact_id: string; role: string; created_at: string }
        Insert: { id?: string; meeting_id: string; contact_id: string; role?: string; created_at?: string }
        Update: { id?: string; meeting_id?: string; contact_id?: string; role?: string; created_at?: string }
      }
      transcripts: {
        Row: { id: string; meeting_id: string; user_id: string; filename: string; file_type: string; file_size: number | null; storage_path: string | null; raw_text: string | null; status: string; error_message: string | null; created_at: string; updated_at: string }
        Insert: { id?: string; meeting_id: string; user_id: string; filename: string; file_type: string; file_size?: number | null; storage_path?: string | null; raw_text?: string | null; status?: string; error_message?: string | null; created_at?: string; updated_at?: string }
        Update: { id?: string; meeting_id?: string; user_id?: string; filename?: string; file_type?: string; file_size?: number | null; storage_path?: string | null; raw_text?: string | null; status?: string; error_message?: string | null; created_at?: string; updated_at?: string }
      }
      meeting_summaries: {
        Row: { id: string; meeting_id: string; user_id: string; overview: string | null; detailed_summary: string | null; topics: any; decisions: any; unresolved_questions: any; key_takeaways: any; participants_mentioned: any; created_at: string; updated_at: string }
        Insert: { id?: string; meeting_id: string; user_id: string; overview?: string | null; detailed_summary?: string | null; topics?: any; decisions?: string[]; unresolved_questions?: string[]; key_takeaways?: string[]; participants_mentioned?: string[]; created_at?: string; updated_at?: string }
        Update: { id?: string; meeting_id?: string; user_id?: string; overview?: string | null; detailed_summary?: string | null; topics?: any; decisions?: string[]; unresolved_questions?: string[]; key_takeaways?: string[]; participants_mentioned?: string[]; created_at?: string; updated_at?: string }
      }
      memory_chunks: {
        Row: { id: string; user_id: string; meeting_id: string; contact_id: string | null; chunk_text: string; source_type: string; source_reference: string | null; meeting_date: string; chunk_sequence: number; created_at: string }
        Insert: { id?: string; user_id: string; meeting_id: string; contact_id?: string | null; chunk_text: string; source_type: string; source_reference?: string | null; meeting_date: string; chunk_sequence?: number; created_at?: string }
        Update: { id?: string; user_id?: string; meeting_id?: string; contact_id?: string | null; chunk_text?: string; source_type?: string; source_reference?: string | null; meeting_date?: string; chunk_sequence?: number; created_at?: string }
      }
      memory_embeddings: {
        Row: { id: string; chunk_id: string; embedding: number[]; model_name: string; created_at: string }
        Insert: { id?: string; chunk_id: string; embedding: number[]; model_name: string; created_at?: string }
        Update: { id?: string; chunk_id?: string; embedding?: number[]; model_name?: string; created_at?: string }
      }
      conversation_sessions: {
        Row: { id: string; user_id: string; title: string | null; created_at: string; updated_at: string }
        Insert: { id?: string; user_id: string; title?: string | null; created_at?: string; updated_at?: string }
        Update: { id?: string; user_id?: string; title?: string | null; created_at?: string; updated_at?: string }
      }
      conversation_messages: {
        Row: { id: string; session_id: string; role: string; content: string; sources: any; created_at: string }
        Insert: { id?: string; session_id: string; role: string; content: string; sources?: any; created_at?: string }
        Update: { id?: string; session_id?: string; role?: string; content?: string; sources?: any; created_at?: string }
      }
    }
    Views: {}
    Functions: {}
    Enums: {}
  }
}