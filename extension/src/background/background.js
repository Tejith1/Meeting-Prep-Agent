// MeetMind Live Copilot - Background Service Worker
// Handles auth state, WebSocket coordination, capture orchestration,
// and message routing between popup, side panel, and content scripts.

const BACKEND_URL = 'http://localhost:8000';
const WS_BASE_URL = 'ws://localhost:8000';

const state = {
  isAuthenticated: false,
  user: null,
  activeSessionId: null,
  captureActive: false,
  tabId: null,
  recordingStartTime: null,
  autoRecordingEnabled: false,
  scheduledMeetings: [],
};

// Meeting URL patterns for automatic detection
const MEETING_PATTERNS = [
  { platform: 'google', pattern: /meet\.google\// },
  { platform: 'zoom', pattern: /zoom\.us\/\/(j\/|meetup)\// },
  { platform: 'teams', pattern: /teams\.microsoft\.com\/meeting\/|microsoft\.com\/teams\/meetup/ },
  { platform: 'other', pattern: null }
];

function isTokenExpired(jwtToken) {
  try {
    const parts = jwtToken.split('.');
    if (parts.length < 2) return false;
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const payload = JSON.parse(atob(base64));
    if (typeof payload.exp === 'number') {
      return payload.exp * 1000 <= Date.now();
    }
    return false;
  } catch {
    return false;
  }
}

function isAuthenticated() {
  return !!state.isAuthenticated && !!state.user && !!state.user.access_token && !isTokenExpired(state.user.access_token);
}

async function loadAuthState() {
  try {
    const data = await chrome.storage.local.get(['meetmind_auth']);
    const saved = data.meetmind_auth?.user;
    if (saved && saved.access_token && !isTokenExpired(saved.access_token)) {
      state.isAuthenticated = true;
      state.user = saved;
    } else if (saved) {
      await clearAuthState();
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

async function verifyBackendToken(token) {
  const meResp = await fetch(`${BACKEND_URL}/api/auth/me`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (meResp.ok) {
    return meResp.json();
  }

  const verifyResp = await fetch(`${BACKEND_URL}/api/auth/verify-token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
  });
  if (verifyResp.ok) {
    return verifyResp.json();
  }
  throw new Error('Token verification failed');
}

async function loginWithCredentials(email, password) {
  const resp = await fetch(`${BACKEND_URL}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.detail || 'Invalid email or password');
  }
  const data = await resp.json();
  const token = data.access_token;
  let user = { email };
  try {
    user = await verifyBackendToken(token);
  } catch {
    // Fallback to email if /me lookup fails
  }
  await saveAuthState({ ...user, access_token: token });
  return state.user;
}

async function syncAuthFromOpenTabs() {
  try {
    const tabs = await chrome.tabs.query({ url: 'http://localhost:3000/*' });
    for (const tab of tabs) {
      if (!tab.id) continue;
      let token = null;
      try {
        const res = await chrome.tabs.sendMessage(tab.id, { type: 'GET_SITE_TOKEN' });
        token = res?.token || null;
      } catch {
        // Content script may not be injected yet on already-open tabs; read directly via scripting
        try {
          const results = await chrome.scripting.executeScript({
            target: { tabId: tab.id },
            func: () => localStorage.getItem('token'),
          });
          token = results?.[0]?.result || null;
        } catch {
          token = null;
        }
      }

      if (token && !isTokenExpired(token)) {
        let user = { email: 'user@meetmind.local' };
        try {
          user = await verifyBackendToken(token);
        } catch {
          // Keep token even if backend check is momentarily unavailable
        }
        await saveAuthState({ ...user, access_token: token });
        return true;
      }
    }
  } catch (e) {
    console.warn('Could not sync auth from MeetMind tabs:', e);
  }
  return false;
}

async function startCaptureSession(meetingUrl, meetingPlatform) {
  if (!isAuthenticated()) {
    throw new Error('Not authenticated');
  }
  const qs = new URLSearchParams({
    meeting_url: meetingUrl || '',
    platform: meetingPlatform || '',
  }).toString();
  const resp = await fetch(`${BACKEND_URL}/api/v1/live-capture/start?${qs}`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${state.user.access_token}`,
    },
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to start capture session');
  }
  const data = await resp.json();
  state.activeSessionId = data.session_id;
  state.captureActive = true;
  state.recordingStartTime = Date.now();
  return data;
}

async function stopCaptureSession() {
  if (!state.activeSessionId) return;
  try {
    await fetch(`${BACKEND_URL}/api/v1/live-capture/${state.activeSessionId}/stop`, {
      method: 'POST',
      headers: state.user?.access_token
        ? { Authorization: `Bearer ${state.user.access_token}` }
        : {},
    });
  } catch (e) {
    console.error('Failed to stop capture session:', e);
  }
  state.activeSessionId = null;
  state.captureActive = false;
  state.recordingStartTime = null;
}

let ws = null;
let wsReconnectTimeout = null;

function connectWebSocket(sessionId) {
  if (ws && ws.readyState === WebSocket.OPEN) return ws;
  const wsUrl = `${WS_BASE_URL}/ws/live-capture/${sessionId}`;
  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    console.log('Live capture WebSocket connected');
    chrome.runtime.sendMessage({ type: 'WS_CONNECTED' }).catch(() => {});
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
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

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    try {
      switch (message.type) {
        case 'AUTH_LOGIN_CREDENTIALS': {
          const user = await loginWithCredentials(message.email, message.password);
          sendResponse({ success: true, user });
          break;
        }

        case 'AUTH_LOGIN':
        case 'AUTH_SYNC': {
          const { token } = message;
          if (!token || isTokenExpired(token)) {
            throw new Error('Token is missing or expired');
          }
          let user = { email: 'user@meetmind.local' };
          try {
            user = await verifyBackendToken(token);
          } catch (e) {
            if (message.type === 'AUTH_LOGIN') {
              throw e;
            }
          }
          await saveAuthState({ ...user, access_token: token });
          sendResponse({ success: true, user: state.user });
          break;
        }

        case 'AUTH_SYNC_TABS': {
          const synced = await syncAuthFromOpenTabs();
          sendResponse({ success: synced, authenticated: isAuthenticated(), user: state.user });
          break;
        }

        case 'AUTH_CHECK': {
          await loadAuthState();
          if (!isAuthenticated()) {
            await syncAuthFromOpenTabs();
          }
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
          const { meetingUrl, platform, tabId } = message;
          const tabIdValue = tabId || sender.tab?.id || null;
          const data = await startCaptureSession(meetingUrl, platform);
          state.tabId = tabIdValue;

          // Inject content script for audio capture
          if (tabIdValue) {
            try {
              await chrome.scripting.executeScript({
                target: { tabId: tabIdValue },
                files: ['src/capture/content.js']
              });
              console.log('Content script injected for tab:', tabIdValue);
            } catch (e) {
              console.warn('Failed to inject content script:', e);
            }
          }

          connectWebSocket(data.session_id);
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
          await loadAuthState();
          sendResponse({
            authenticated: isAuthenticated(),
            captureActive: state.captureActive,
            sessionId: state.activeSessionId,
            user: state.user,
            recordingStartTime: state.recordingStartTime,
          });
          break;
        }

        default:
          sendResponse({ error: 'Unknown message type' });
      }
    } catch (err) {
      sendResponse({ success: false, error: err.message });
    }
  })();
  return true;
});

chrome.runtime.onInstalled.addListener(() => {
  loadAuthState();
  syncAuthFromOpenTabs();
});

chrome.tabs.onRemoved.addListener((tabId) => {
  if (state.tabId && tabId === state.tabId) {
    disconnectWebSocket();
    stopCaptureSession();
  }
});

// Automatic meeting recording detection
async function detectAndStartRecording() {
  if (!state.autoRecordingEnabled || !isAuthenticated()) return;

  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    for (const tab of tabs) {
      if (!tab.url || tab.url.startsWith('chrome://') || tab.url.startsWith('chrome-extension://')) continue;

      const detected = detectMeetingPlatform(tab.url);
      if (detected && !state.captureActive) {
        console.log(`Auto-detected ${detected.platform} meeting, starting recording...`);
        await startCaptureSession(tab.url, detected.platform);

        // Inject content script
        if (tab.id) {
          try {
            await chrome.scripting.executeScript({
              target: { tabId: tab.id },
              files: ['src/capture/content.js']
            });
          } catch (e) {
            console.warn('Failed to inject content script:', e);
          }
        }

        // Connect WebSocket
        if (state.activeSessionId) {
          connectWebSocket(state.activeSessionId);
        }

        // Notify popup
        chrome.runtime.sendMessage({ type: 'CAPTURE_AUTO_STARTED', session_id: state.activeSessionId });
      }
    }
  } catch (e) {
    console.warn('Error in meeting detection:', e);
  }
}

function detectMeetingPlatform(url) {
  for (const { platform, pattern } of MEETING_PATTERNS) {
    if (pattern && pattern.test(url)) {
      return { platform, url };
    }
  }
  return null;
}

// Watch for tab updates to detect meeting starts
let detectionTimeout = null;
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && tab.url) {
    clearTimeout(detectionTimeout);
    detectionTimeout = setTimeout(() => {
      detectAndStartRecording();
    }, 1000);
  }
});

// Toggle auto-recording
async function setAutoRecording(enabled) {
  state.autoRecordingEnabled = enabled;
  if (enabled) {
    await detectAndStartRecording();
  }
}

// Export for external use
chrome.runtime.setAutoRecording = setAutoRecording;

console.log('MeetMind Live Copilot background worker loaded');
