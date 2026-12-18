// MeetMind Live Copilot - Popup JS
// Communicates with background worker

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
  const meetingUrlInput = document.getElementById('meetingUrlInput');
  const platformSelect = document.getElementById('platformSelect');
  const connectBtn = document.getElementById('connectBtn');
  const disconnectBtn = document.getElementById('disconnectBtn');
  const logoutBtn = document.getElementById('logoutBtn');
  const authSection = document.getElementById('authSection');
  const captureSection = document.getElementById('captureSection');
  const errorBox = document.getElementById('errorBox');
  const recordingTimerEl = document.getElementById('recordingTimer');
  const timerSection = document.getElementById('timerSection');

  let activeTabId = null;
  let recordingStartTime = null;
  let timerInterval = null;

  function showError(msg) {
    if (!msg) {
      errorBox.style.display = 'none';
      errorBox.textContent = '';
      return;
    }
    errorBox.textContent = msg;
    errorBox.style.display = 'block';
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
        if (tab.url && !meetingUrlInput.value) {
          meetingUrlInput.value = tab.url;
          platformSelect.value = detectPlatform(tab.url);
        }
      }
    } catch (e) {
      console.warn('Could not read active tab:', e);
    }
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
      } else {
        authStatusEl.textContent = 'Not signed in';
        authStatusEl.className = 'badge badge-off';
        authSection.style.display = 'block';
        captureSection.style.display = 'none';
      }
    } catch (e) {
      authStatusEl.textContent = 'Error';
      authStatusEl.className = 'badge badge-off';
    }
  }

  async function loadCaptureState() {
    try {
      const response = await chrome.runtime.sendMessage({ type: 'CAPTURE_STATUS' });
      const captured = Boolean(response && response.captureActive);
      if (captured) {
        captureStatusEl.textContent = 'Recording...';
        timerSection.style.display = 'block';
        // Use start time from background if available, otherwise set new time
        if (response && response.recordingStartTime) {
          recordingStartTime = response.recordingStartTime;
        } else {
          recordingStartTime = Date.now();
        }
        startRecordingTimer();
        connectBtn.disabled = true;
        disconnectBtn.disabled = false;
      } else {
        captureStatusEl.textContent = 'Not recording';
        timerSection.style.display = 'none';
        stopRecordingTimer();
        connectBtn.disabled = false;
        disconnectBtn.disabled = true;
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
    if (recordingTimerEl) {
      recordingTimerEl.textContent = '00:00:00';
    }
  }

  function updateTimerDisplay() {
    if (!recordingStartTime) return;
    const elapsed = Math.floor((Date.now() - recordingStartTime) / 1000);
    const hours = Math.floor(elapsed / 3600);
    const minutes = Math.floor((elapsed % 3600) / 60);
    const seconds = elapsed % 60;
    const formatted = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    if (recordingTimerEl) {
      recordingTimerEl.textContent = formatted;
    }
  }

  async function refreshUI() {
    await loadAuthState();
    await loadCaptureState();
  }

  // Email + Password Login
  loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');
    const email = emailInput.value.trim();
    const password = passwordInput.value;
    if (!email || !password) return;

    try {
      const response = await chrome.runtime.sendMessage({
        type: 'AUTH_LOGIN_CREDENTIALS',
        email,
        password,
      });
      if (response && response.success) {
        passwordInput.value = '';
        await refreshUI();
      } else {
        showError(response?.error || 'Login failed');
      }
    } catch (err) {
      showError(err.message);
    }
  });

  // Sync from open MeetMind localhost:3000 tab
  syncBtn.addEventListener('click', async () => {
    showError('');
    try {
      const response = await chrome.runtime.sendMessage({ type: 'AUTH_SYNC_TABS' });
      if (response && response.authenticated) {
        await refreshUI();
      } else {
        showError('No signed-in MeetMind tab found on http://localhost:3000. Sign in on the web app or enter your email & password above.');
      }
    } catch (err) {
      showError(err.message);
    }
  });

  // Manual token fallback
  tokenForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');
    const token = tokenInput.value.trim();
    if (!token) return;

    try {
      const response = await chrome.runtime.sendMessage({ type: 'AUTH_LOGIN', token });
      if (response && response.success) {
        tokenInput.value = '';
        await refreshUI();
      } else {
        showError(response?.error || 'Invalid token');
      }
    } catch (err) {
      showError(err.message);
    }
  });

  // Logout
  logoutBtn.addEventListener('click', async () => {
    showError('');
    await chrome.runtime.sendMessage({ type: 'AUTH_LOGOUT' });
    await refreshUI();
  });

  // Start capture session
  connectBtn.addEventListener('click', async () => {
    showError('');
    const meetingUrl = meetingUrlInput.value.trim();
    const platform = platformSelect.value;
    if (!meetingUrl) {
      showError('Please enter a meeting URL');
      return;
    }

    try {
      const response = await chrome.runtime.sendMessage({
        type: 'CAPTURE_START',
        meetingUrl,
        platform,
        tabId: activeTabId,
      });
      if (response && response.success) {
        await refreshUI();
      } else {
        showError(response?.error || 'Failed to start recording');
      }
    } catch (err) {
      showError(err.message);
    }
  });

  // Stop capture
  disconnectBtn.addEventListener('click', async () => {
    showError('');
    try {
      await chrome.runtime.sendMessage({ type: 'CAPTURE_STOP' });
      await refreshUI();
    } catch (err) {
      showError(err.message);
    }
  });

  chrome.runtime.onMessage.addListener((message) => {
    if (message.type === 'CAPTURE_STARTED' || message.type === 'CAPTURE_STOPPED') {
      refreshUI();
    }
  });

  populateActiveTab();
  refreshUI();
});
