// MeetMind Live Copilot - Auth module
// Handles Supabase token storage and JWT validation

const BACKEND_URL = 'http://localhost:8000';

async function verifyToken(token) {
  const resp = await fetch(`${BACKEND_URL}/auth/verify-token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
  });
  if (!resp.ok) throw new Error('Invalid token');
  return resp.json();
}

async function loginWithSupabase(supabaseUrl, supabaseAnonKey, email, password) {
  // Use Supabase REST to get session
  const resp = await fetch(`${supabaseUrl}/auth/v1/token?grant_type=password`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'apikey': supabaseAnonKey },
    body: JSON.stringify({ email, password }),
  });
  if (!resp.ok) throw new Error('Login failed');
  const session = await resp.json();
  // Verify token with our backend
  const user = await verifyToken(session.access_token);
  return { access_token: session.access_token, user };
}

export { loginWithSupabase, verifyToken };
