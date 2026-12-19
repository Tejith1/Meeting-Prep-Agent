// MeetMind Live Copilot - Popup JS
document.addEventListener('DOMContentLoaded', () => {
  const loginForm = document.getElementById('loginForm');
  const emailInput = document.getElementById('emailInput');
  const passwordInput = document.getElementById('passwordInput');
  const tokenForm = document.getElementById('tokenForm');
  const tokenInput = document.getElementById('tokenInput');
  const syncBtn = document.getElementById('syncBtn');
  const authStatusEl = document.getElementById('authStatus');
  const userEmailEl = document.getElementById('userEmail');
  const captureStatusEl = document.getElementById('captureStatus');
  const meetingSelect = document.getElementById('meetingSelect');
  const meetingUrlInput = document.getElementById('meetingUrlInput');
  const platformSelect = document.getElementById('platformSelect');
  const connectBtn = document.getElementById('connectBtn');
  const disconnectBtn = document.getElementById('disconnectBtn');
  const logoutBtn = document.getElementById('logoutBtn');
  const authSection = document.getElementById('authSection');
  const captureSection = document.getElementById('captureSection');
  const errorBox = document.getElementById('errorBox');
  const resultBox = document.getElementById('resultBox');
  const recordingTimerEl = document.getElementById('recordingTimer');
  const timerSection = document.getElementById('timerSection');
  const liveTranscriptBox = document.getElementById('liveTranscriptBox');
  const audioMeterRow = document.getElementById('audioMeterRow');
  const audioLevelLabel = document.getElementById('audioLevelLabel');
  const chunksSentLabel = document.getElementById('chunksSentLabel');
  const audioMeterBar = document.getElementById('audioMeterBar');

  let activeTabId = null;
  let recordingStartTime = null;
  let timerInterval = null;
  let transcriptPollInterval = null;
  let currentSessionId = null;

  function showError(msg) {
    if (!msg) {
      errorBox.style.display = 'none';
      errorBox.textContent = '';
      return;
    }
    errorBox.textContent = msg;
    errorBox.style.display = 'block';
  }

  function showResult(result) {
    if (!result || !result.meeting_id) {
      resultBox.style.display = 'none';
      return;
    }
    const taskCount = result.stages?.action_items?.count ?? 0;
    resultBox.innerHTML = `Transcript saved &amp; processed (${taskCount} tasks classified). <a href="http://localhost:3000/meetings/${result.meeting_id}" target="_blank">Open meeting →</a>`;
    resultBox.style.display = 'block';
  }

  function detectPlatform(url) {
    if (!url) return 'other';
    if (url.includes('meet.google.com')) return 'google';
    if (url.includes('zoom.us')) return 'zoom';
    if (url.includes('teams.microsoft.com')) return 'teams';
    return 'other';
  }

  async function populateActiveTab() {
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (tab) {
        activeTabId = tab.id || null;
        const url = tab.url || '';
        const isInternal =
          url.startsWith('chrome://') ||
          url.startsWith('edge://') ||
          url.startsWith('chrome-extension://') ||
          url.startsWith('about:');
        if (url && !isInternal && !meetingUrlInput.value) {
          meetingUrlInput.value = url;
          platformSelect.value = detectPlatform(url);
        }
      }
    } catch {}
  }

  async function loadMeetingsDropdown() {
    try {
      const resp = await chrome.runtime.sendMessage({ type: 'GET_MEETINGS' });
      const meetings = Array.isArray(resp?.meetings) ? resp.meetings : [];
      const currentVal = meetingSelect.value;
      meetingSelect.innerHTML = '<option value="">Auto-match URL / create meeting</option>';
      for (const m of meetings) {
        const opt = document.createElement('option');
        opt.value = m.id;
        opt.textContent = `${m.title} (${new Date(m.meeting_date).toLocaleDateString()})`;
        meetingSelect.appendChild(opt);
      }
      if (currentVal) meetingSelect.value = currentVal;
    } catch {}
  }

  async function loadAuthState() {
    try {
      const response = await chrome.runtime.sendMessage({ type: 'AUTH_CHECK' });
      if (response && response.authenticated) {
        authStatusEl.textContent = 'Signed in';
        authStatusEl.className = 'badge badge-on';
        userEmailEl.textContent = response.user?.email || 'Signed in';
        authSection.style.display = 'none';
        captureSection.style.display = 'block';
        await loadMeetingsDropdown();
      } else {
        authStatusEl.textContent = 'Not signed in';
        authStatusEl.className = 'badge badge-off';
        authSection.style.display = 'block';
        captureSection.style.display = 'none';
      }
    } catch {
      authStatusEl.textContent = 'Error';
      authStatusEl.className = 'badge badge-off';
    }
  }

  function renderTranscript(entries) {
    if (!entries || !entries.length) {
      liveTranscriptBox.style.display = 'none';
      return;
    }
    liveTranscriptBox.style.display = 'block';
    liveTranscriptBox.innerHTML = '';
    for (const e of entries.slice(-8)) {
      const line = document.createElement('div');
      line.style.marginBottom = '3px';
      line.textContent = `${e.speaker}: ${e.text}`;
      liveTranscriptBox.appendChild(line);
    }
    liveTranscriptBox.scrollTop = liveTranscriptBox.scrollHeight;
  }

  function startTranscriptPolling(sessionId) {
    if (transcriptPollInterval) clearInterval(transcriptPollInterval);
    if (!sessionId) return;
    currentSessionId = sessionId;
    const poll = async () => {
      try {
        const res = await fetch(`http://localhost:8000/api/v1/live-capture/${sessionId}/transcript`);
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data.entries) && data.entries.length > 0) {
            renderTranscript(data.entries);
          }
          if (data.meeting_id && meetingSelect.value !== data.meeting_id) {
            // Reflect auto-linked meeting ID
            for (const opt of meetingSelect.options) {
              if (opt.value === data.meeting_id) {
                meetingSelect.value = data.meeting_id;
                break;
              }
            }
          }
        }
      } catch {}
    };
    poll();
    transcriptPollInterval = setInterval(poll, 2000);
  }

  function stopTranscriptPolling() {
    if (transcriptPollInterval) {
      clearInterval(transcriptPollInterval);
      transcriptPollInterval = null;
    }
    currentSessionId = null;
  }

  function updateAudioMeter(rms, chunksSent) {
    if (!audioMeterRow) return;
    audioMeterRow.style.display = 'block';
    const pct = Math.min(100, Math.round(Math.sqrt(Math.max(0, rms || 0)) * 320));
    audioMeterBar.style.width = `${pct}%`;
    audioMeterBar.style.background = pct > 5 ? '#10b981' : '#f59e0b';
    audioLevelLabel.textContent = pct > 5 ? 'Audio detected' : 'Listening (whisper-ready)...';
    chunksSentLabel.textContent = `${chunksSent || 0} chunks`;
  }

  async function loadCaptureState() {
    try {
      const response = await chrome.runtime.sendMessage({ type: 'CAPTURE_STATUS' });
      const captured = Boolean(response && response.captureActive);
      if (captured) {
        captureStatusEl.textContent = 'Recording tab audio...';
        timerSection.style.display = 'flex';
        recordingStartTime = response.recordingStartTime || Date.now();
        startRecordingTimer();
        connectBtn.disabled = true;
        disconnectBtn.disabled = false;
        updateAudioMeter(response.audioRms, response.chunksSent);
        renderTranscript(response.recentTranscript || []);
        startTranscriptPolling(response.sessionId);
      } else {
        captureStatusEl.textContent = 'Not recording';
        timerSection.style.display = 'none';
        if (audioMeterRow) audioMeterRow.style.display = 'none';
        stopRecordingTimer();
        stopTranscriptPolling();
        connectBtn.disabled = false;
        disconnectBtn.disabled = true;
        if (response?.lastProcessedResult?.meeting_id) {
          showResult(response.lastProcessedResult);
        }
      }
    } catch (e) {
      console.error('Failed to load capture state:', e);
    }
  }

  function startRecordingTimer() {
    if (timerInterval) clearInterval(timerInterval);
    updateTimerDisplay();
    timerInterval = setInterval(updateTimerDisplay, 1000);
  }

  function stopRecordingTimer() {
    recordingStartTime = null;
    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }
    recordingTimerEl.textContent = '00:00:00';
  }

  function updateTimerDisplay() {
    if (!recordingStartTime) return;
    const elapsed = Math.floor((Date.now() - recordingStartTime) / 1000);
    const h = String(Math.floor(elapsed / 3600)).padStart(2, '0');
    const m = String(Math.floor((elapsed % 3600) / 60)).padStart(2, '0');
    const s = String(elapsed % 60).padStart(2, '0');
    recordingTimerEl.textContent = `${h}:${m}:${s}`;
  }

  async function refreshUI() {
    await loadAuthState();
    await loadCaptureState();
  }

  loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');
    const response = await chrome.runtime.sendMessage({
      type: 'AUTH_LOGIN_CREDENTIALS',
      email: emailInput.value.trim(),
      password: passwordInput.value,
    });
    if (response?.success) {
      passwordInput.value = '';
      await refreshUI();
    } else {
      showError(response?.error || 'Login failed');
    }
  });

  syncBtn.addEventListener('click', async () => {
    showError('');
    const response = await chrome.runtime.sendMessage({ type: 'AUTH_SYNC_TABS' });
    if (response?.authenticated) await refreshUI();
    else showError('No signed-in MeetMind tab found on http://localhost:3000.');
  });

  tokenForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');
    const response = await chrome.runtime.sendMessage({ type: 'AUTH_LOGIN', token: tokenInput.value.trim() });
    if (response?.success) {
      tokenInput.value = '';
      await refreshUI();
    } else {
      showError(response?.error || 'Invalid token');
    }
  });

  logoutBtn.addEventListener('click', async () => {
    showError('');
    resultBox.style.display = 'none';
    await chrome.runtime.sendMessage({ type: 'AUTH_LOGOUT' });
    await refreshUI();
  });

  connectBtn.addEventListener('click', async () => {
    showError('');
    resultBox.style.display = 'none';
    const meetingUrl = meetingUrlInput.value.trim();
    const platform = platformSelect.value;
    const meetingId = meetingSelect.value || null;
    connectBtn.disabled = true;
    const response = await chrome.runtime.sendMessage({
      type: 'CAPTURE_START',
      meetingUrl,
      platform,
      tabId: activeTabId,
      meetingId,
    });
    if (response?.success) {
      if (response.meetingId) {
        await loadMeetingsDropdown();
        meetingSelect.value = response.meetingId;
      }
      await refreshUI();
    } else {
      connectBtn.disabled = false;
      showError(response?.error || 'Failed to start recording');
    }
  });

  disconnectBtn.addEventListener('click', async () => {
    showError('');
    disconnectBtn.disabled = true;
    captureStatusEl.textContent = 'Saving & classifying tasks...';
    const response = await chrome.runtime.sendMessage({ type: 'CAPTURE_STOP' });
    if (response && response.success === false) {
      showError(response.error || 'Failed to stop recording');
    } else if (response?.result?.meeting_id) {
      showResult(response.result);
    } else if (!response?.result?.transcript_length) {
      showError('Recording stopped, but no speech was detected.');
    }
    await refreshUI();
  });

  chrome.runtime.onMessage.addListener((message) => {
    if (message.type === 'CAPTURE_STARTED' || message.type === 'CAPTURE_STOPPED') {
      refreshUI();
    }
    if (message.type === 'AUDIO_STATS_UPDATE') {
      updateAudioMeter(message.rms, message.chunksSent);
    }
    if (message.type === 'TRANSCRIPT_UPDATE' && message.payload?.type === 'transcript' && message.payload.text) {
      // Append directly without resetting timer or polling intervals
      liveTranscriptBox.style.display = 'block';
      const line = document.createElement('div');
      line.style.marginBottom = '3px';
      line.textContent = `${message.payload.speaker || 'Speaker 1'}: ${message.payload.text}`;
      liveTranscriptBox.appendChild(line);
      liveTranscriptBox.scrollTop = liveTranscriptBox.scrollHeight;
    }
  });

  populateActiveTab();
  refreshUI();
});
