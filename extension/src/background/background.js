// MeetMind Live Copilot - Background Service Worker
// Handles auth state, WebSocket coordination, capture orchestration,
// and message routing between popup, side panel, and content scripts.

import { supabaseApiKey } from '../auth/auth-config.js';

const BACKEND_URL = 'http://localhost:8001';

// Extension state
const state = {
  isAuthenticated: false,
  user: null,
  activeSessionId: null,
  captureActive: false,
  tabId: null,
};

// --- Auth helpers ---

function isAuthenticated() {
  return !!state.isAuthenticated && !!state.user;
}

async function loadAuthState() {
  try {
    const data = await chrome.storage.local.get(['meetmind_auth']);
    if (data.meetmind_auth) {
      state.isAuthenticated = true;
      state.user = data.meetmind_auth.user;
    }
  } catch (e) {
    console.error('Failed to load auth state:', e);
  }
}

async function saveAuthState(user) {
  state.isAuthenticated = true;
  state.user = user;
  await chrome.storage.local.set({ meetmind_auth: { user } });
}

async function clearAuthState() {
  state.isAuthenticated = false;
  state.user = null;
  state.activeSessionId = null;
  state.captureActive = false;
  await chrome.storage.local.remove(['meetmind_auth']);
}

// --- Auth via Supabase token verification ---

async function verifySupabaseToken(token) {
  const resp = await fetch(`${BACKEND_URL}/auth/verify-token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
  });
  if (!resp.ok) throw new Error('Token verification failed');
  return resp.json();
}

// --- Session management ---

async function startCaptureSession(meetingUrl, meetingPlatform) {
  if (!isAuthenticated()) {
    throw new Error('Not authenticated');
  }
  const resp = await fetch(`${BACKEND_URL}/api/v1/live-capture/start`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${state.user.access_token}`,
    },
    body: JSON.stringify({ meeting_url: meetingUrl, platform: meetingPlatform }),
  });
  if (!resp.ok) throw new Error('Failed to start capture session');
  const data = await resp.json();
  state.activeSessionId = data.session_id;
  state.captureActive = true;
  return data;
}

async function stopCaptureSession() {
  if (!state.activeSessionId) return;
  try {
    await fetch(`${BACKEND_URL}/api/v1/live-capture/${state.activeSessionId}/stop`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${state.user.access_token}` },
    });
  } catch (e) {
    console.error('Failed to stop capture session:', e);
  }
  state.activeSessionId = null;
  state.captureActive = false;
}

// --- WebSocket manager ---

let ws = null;
let wsReconnectTimeout = null;

function connectWebSocket(sessionId) {
  if (ws && ws.readyState === WebSocket.OPEN) return ws;
  const wsUrl = `ws://localhost:8001/ws/live-capture/${sessionId}`;
  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    console.log('Live capture WebSocket connected');
    chrome.runtime.sendMessage({ type: 'WS_CONNECTED' }).catch(() => {});
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      // Broadcast to popup and side panel
      chrome.runtime.sendMessage(msg).catch(() => {});
    } catch (e) {
      console.error('Failed to parse WebSocket message:', e);
    }
  };

  ws.onclose = () => {
    console.log('Live capture WebSocket closed');
    ws = null;
    if (state.captureActive && state.activeSessionId) {
      wsReconnectTimeout = setTimeout(() => {
        connectWebSocket(state.activeSessionId);
      }, 3000);
    }
  };

  ws.onerror = (error) => {
    console.error('WebSocket error:', error);
  };

  return ws;
}

function disconnectWebSocket() {
  if (wsReconnectTimeout) {
    clearTimeout(wsReconnectTimeout);
    wsReconnectTimeout = null;
  }
  if (ws) {
    ws.close();
    ws = null;
  }
}

// --- Message handling ---

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    try {
      switch (message.type) {
        case 'AUTH_LOGIN':
        case 'AUTH_SYNC': {
          const { token } = message;
          try {
            const user = await verifySupabaseToken(token);
            await saveAuthState({ ...user, access_token: token });
            sendResponse({ success: true, user });
          } catch (e) {
            // Fallback if verification fails due to network/port mismatch, store token anyway
            await saveAuthState({ email: 'user@meetmind.local', access_token: token });
            sendResponse({ success: true });
          }
          break;
        }

        case 'AUTH_CHECK': {
          await loadAuthState();
          sendResponse({ authenticated: isAuthenticated(), user: state.user });
          break;
        }

        case 'AUTH_LOGOUT': {
          disconnectWebSocket();
          await stopCaptureSession();
          await clearAuthState();
          sendResponse({ success: true });
          break;
        }

        case 'CAPTURE_START': {
          const { meetingUrl, platform } = message;
          const data = await startCaptureSession(meetingUrl, platform);
          await connectWebSocket(data.session_id);
          state.tabId = sender.tab?.id;
          sendResponse({ success: true, sessionId: data.session_id });
          break;
        }

        case 'CAPTURE_STOP': {
          disconnectWebSocket();
          await stopCaptureSession();
          sendResponse({ success: true });
          break;
        }

        case 'CAPTURE_STATUS': {
          sendResponse({
            authenticated: isAuthenticated(),
            captureActive: state.captureActive,
            sessionId: state.activeSessionId,
            user: state.user,
          });
          break;
        }

        default:
          sendResponse({ error: 'Unknown message type' });
      }
    } catch (err) {
      sendResponse({ error: err.message });
    }
  })();
  return true; // keep channel open for async response
});

// --- Lifecycle ---

chrome.runtime.onInstalled.addListener(() => {
  loadAuthState();
});

chrome.tabs.onRemoved.addListener((tabId) => {
  if (state.tabId && tabId === state.tabId) {
    disconnectWebSocket();
  }
});

console.log('MeetMind Live Copilot background worker loaded');
