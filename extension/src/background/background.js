// MeetMind Live Copilot - Background Service Worker (Manifest V3)
// Uses offscreen document + chrome.tabCapture.getMediaStreamId for reliable tab audio capture.

const BACKEND_URL = 'http://localhost:8000';
const WS_BASE_URL = 'ws://localhost:8000';
const OFFSCREEN_DOCUMENT_PATH = 'src/offscreen/offscreen.html';

const state = {
  isAuthenticated: false,
  user: null,
  activeSessionId: null,
  activeMeetingId: null,
  captureActive: false,
  tabId: null,
  recordingStartTime: null,
  autoRecordingEnabled: false,
  recentTranscript: [],
  lastProcessedResult: null,
};

// Fixed meeting URL patterns
const MEETING_PATTERNS = [
  { platform: 'google', pattern: /meet\.google\.com\// },
  { platform: 'zoom', pattern: /zoom\.us\/(j|wc|meetup)\// },
  { platform: 'teams', pattern: /teams\.microsoft\.com\/(l\/meetup-join|meeting)/ },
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
  state.activeMeetingId = null;
  state.captureActive = false;
  state.recentTranscript = [];
  await chrome.storage.local.remove(['meetmind_auth']);
}

async function verifyBackendToken(token) {
  const meResp = await fetch(`${BACKEND_URL}/api/auth/me`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (meResp.ok) return meResp.json();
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
  } catch { }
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
        } catch { }
        await saveAuthState({ ...user, access_token: token });
        return true;
      }
    }
  } catch (e) {
    console.warn('Could not sync auth from MeetMind tabs:', e);
  }
  return false;
}

async function hasOffscreenDocument() {
  try {
    if (chrome.runtime.getContexts) {
      const existingContexts = await chrome.runtime.getContexts({
        contextTypes: ['OFFSCREEN_DOCUMENT'],
        documentUrls: [chrome.runtime.getURL(OFFSCREEN_DOCUMENT_PATH)],
      });
      return existingContexts.length > 0;
    }
  } catch { }
  return false;
}

async function ensureOffscreenDocument() {
  if (await hasOffscreenDocument()) return;
  await chrome.offscreen.createDocument({
    url: OFFSCREEN_DOCUMENT_PATH,
    reasons: ['USER_MEDIA'],
    justification: 'Capture tab audio for live meeting transcription',
  });
}

async function closeOffscreenSafely() {
  try {
    if (await hasOffscreenDocument()) {
      await chrome.runtime.sendMessage({ type: 'OFFSCREEN_STOP_CAPTURE' }).catch(() => { });
      await new Promise((r) => setTimeout(r, 150));
      await chrome.offscreen.closeDocument().catch(() => { });
    }
  } catch { }
}

async function requestTabStreamId(tabId) {
  return new Promise((resolve, reject) => {
    chrome.tabCapture.getMediaStreamId({ targetTabId: tabId }, (id) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
      } else {
        resolve(id);
      }
    });
  });
}

async function startCaptureSession(meetingUrl, meetingPlatform, tabId, meetingId, title) {
  await loadAuthState();
  if (!isAuthenticated()) {
    throw new Error('Not authenticated. Please sign in first.');
  }

  // Validate capturable tab URL before invoking tabCapture
  if (tabId) {
    try {
      const tab = await chrome.tabs.get(tabId);
      const url = tab?.url || '';
      if (url.startsWith('chrome://') || url.startsWith('edge://') || url.startsWith('chrome-extension://') || url.startsWith('about:')) {
        throw new Error('Switch to your Google Meet, Zoom, or Teams tab first, then click Start Recording.');
      }
    } catch (e) {
      if (e?.message?.includes('Switch to your')) throw e;
    }
  }

  // Always release any stale offscreen tabCapture stream before starting a new one
  await closeOffscreenSafely();
  await new Promise((r) => setTimeout(r, 150));

  let streamId = null;
  if (tabId) {
    try {
      streamId = await requestTabStreamId(tabId);
    } catch (firstErr) {
      const msg = (firstErr?.message || '').toLowerCase();
      if (msg.includes('active stream')) {
        // Force close any lingering offscreen context and retry once
        await closeOffscreenSafely();
        await new Promise((r) => setTimeout(r, 350));
        try {
          streamId = await requestTabStreamId(tabId);
        } catch (retryErr) {
          throw new Error(
            'This tab still has an active audio capture stream from before reloading. Refresh the Google Meet tab once (F5) or stop the old recording, then click Start Recording again.'
          );
        }
      } else {
        throw firstErr;
      }
    }
  }

  const resp = await fetch(`${BACKEND_URL}/api/v1/live-capture/start`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${state.user.access_token}`,
    },
    body: JSON.stringify({
      meeting_url: meetingUrl || '',
      platform: meetingPlatform || 'other',
      meeting_id: meetingId || null,
      title: title || null,
    }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to start capture session');
  }
  const data = await resp.json();
  state.activeSessionId = data.session_id;
  state.activeMeetingId = data.meeting_id || meetingId || null;
  state.captureActive = true;
  state.tabId = tabId || null;
  state.recordingStartTime = Date.now();
  state.recentTranscript = [];
  state.lastProcessedResult = null;
  await chrome.storage.local.set({
    meetmind_capture: {
      sessionId: data.session_id,
      meetingId: state.activeMeetingId,
      meetingTitle: data.meeting_title || null,
      recordingStartTime: state.recordingStartTime,
    },
  });

  // Start real MV3 tab audio capture via offscreen document
  if (tabId && streamId) {
    try {
      await ensureOffscreenDocument();
      const offscreenResp = await chrome.runtime.sendMessage({
        type: 'OFFSCREEN_START_CAPTURE',
        streamId,
        sessionId: data.session_id,
        wsBaseUrl: WS_BASE_URL,
      });
      if (!offscreenResp?.success) {
        throw new Error(offscreenResp?.error || 'Failed to start audio capture');
      }
    } catch (err) {
      // Roll back cleanly so no ghost "recording" session remains
      await closeOffscreenSafely();
      await fetch(`${BACKEND_URL}/api/v1/live-capture/${data.session_id}/stop`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${state.user.access_token}`,
        },
        body: JSON.stringify({ auto_process: false }),
      }).catch(() => { });
      state.activeSessionId = null;
      state.activeMeetingId = null;
      state.captureActive = false;
      state.recordingStartTime = null;
      state.tabId = null;
      await chrome.storage.local.remove(['meetmind_capture']);
      throw err;
    }
  }

  return data;
}

async function stopCaptureSession() {
  // Recover session metadata if MV3 service worker restarted mid-recording
  if (!state.activeSessionId) {
    const saved = await chrome.storage.local.get(['meetmind_capture']).catch(() => ({}));
    if (saved?.meetmind_capture?.sessionId) {
      state.activeSessionId = saved.meetmind_capture.sessionId;
      state.activeMeetingId = saved.meetmind_capture.meetingId || null;
    }
  }

  const sessionId = state.activeSessionId;
  const meetingId = state.activeMeetingId;
  const fallbackText = state.recentTranscript.map((e) => `${e.speaker}: ${e.text}`).join('\n');

  try {
    await chrome.runtime.sendMessage({ type: 'OFFSCREEN_STOP_CAPTURE' });
  } catch { }

  // Brief pause so final WAV frame lands on backend
  await new Promise((r) => setTimeout(r, 400));
  await closeOffscreenSafely();

  let stopResult = null;
  if (sessionId) {
    try {
      const resp = await fetch(`${BACKEND_URL}/api/v1/live-capture/${sessionId}/stop`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(state.user?.access_token ? { Authorization: `Bearer ${state.user.access_token}` } : {}),
        },
        body: JSON.stringify({
          meeting_id: meetingId || null,
          transcript_text: fallbackText || null,
          auto_process: true,
        }),
      });
      if (resp.ok) {
        stopResult = await resp.json();
        state.lastProcessedResult = stopResult;
      }
    } catch (e) {
      console.error('Failed to stop capture session:', e);
    }
  }

  state.activeSessionId = null;
  state.activeMeetingId = null;
  state.captureActive = false;
  state.recordingStartTime = null;
  state.tabId = null;
  state.recentTranscript = [];
  await chrome.storage.local.remove(['meetmind_capture']);
  return stopResult;
}

async function fetchUserMeetings() {
  await loadAuthState();
  if (!isAuthenticated()) return [];
  const resp = await fetch(`${BACKEND_URL}/api/meetings?limit=25`, {
    headers: { Authorization: `Bearer ${state.user.access_token}` },
  });
  if (!resp.ok) return [];
  return resp.json();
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
            if (message.type === 'AUTH_LOGIN') throw e;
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
          if (!isAuthenticated()) await syncAuthFromOpenTabs();
          sendResponse({ authenticated: isAuthenticated(), user: state.user });
          break;
        }

        case 'AUTH_LOGOUT': {
          await stopCaptureSession();
          await clearAuthState();
          sendResponse({ success: true });
          break;
        }

        case 'GET_MEETINGS': {
          const meetings = await fetchUserMeetings();
          sendResponse({ success: true, meetings });
          break;
        }

        case 'LIVE_TRANSCRIPT_EVENT': {
          const payload = message.payload;
          if (payload && payload.type === 'transcript' && payload.text && payload.is_final !== false) {
            state.recentTranscript.push({
              speaker: payload.speaker || 'Speaker 1',
              text: payload.text,
            });
            if (state.recentTranscript.length > 500) {
              state.recentTranscript = state.recentTranscript.slice(-500);
            }
          }
          // Forward to popup/sidepanel listeners
          chrome.runtime.sendMessage({ type: 'TRANSCRIPT_UPDATE', payload }).catch(() => { });
          sendResponse({ success: true });
          break;
        }

        case 'CAPTURE_START': {
          const { meetingUrl, platform, tabId, meetingId, title } = message;
          const resolvedTabId = tabId || sender.tab?.id || null;
          const data = await startCaptureSession(meetingUrl, platform, resolvedTabId, meetingId, title);
          sendResponse({
            success: true,
            sessionId: data.session_id,
            meetingId: data.meeting_id || null,
            meetingTitle: data.meeting_title || null,
          });
          break;
        }

        case 'CAPTURE_STOP': {
          const result = await stopCaptureSession();
          sendResponse({ success: true, result });
          break;
        }

        case 'CAPTURE_STATUS': {
          await loadAuthState();
          // Restore capture state from storage / offscreen doc if service worker restarted
          if (!state.captureActive && (await hasOffscreenDocument())) {
            const offStatus = await chrome.runtime.sendMessage({ type: 'OFFSCREEN_STATUS' }).catch(() => null);
            const saved = await chrome.storage.local.get(['meetmind_capture']).catch(() => ({}));
            if (offStatus?.isCapturing) {
              state.captureActive = true;
              state.activeSessionId = offStatus.sessionId || saved?.meetmind_capture?.sessionId || null;
              state.activeMeetingId = saved?.meetmind_capture?.meetingId || null;
              state.recordingStartTime = saved?.meetmind_capture?.recordingStartTime || Date.now();
            }
          }
          sendResponse({
            authenticated: isAuthenticated(),
            captureActive: state.captureActive,
            sessionId: state.activeSessionId,
            meetingId: state.activeMeetingId,
            user: state.user,
            recordingStartTime: state.recordingStartTime,
            recentTranscript: state.recentTranscript.slice(-30),
            lastProcessedResult: state.lastProcessedResult,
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
  if (state.tabId && tabId === state.tabId && state.captureActive) {
    stopCaptureSession();
  }
});

console.log('MeetMind Live Copilot background worker loaded (MV3 Offscreen)');
