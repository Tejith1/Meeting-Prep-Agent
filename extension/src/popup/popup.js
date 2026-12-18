// MeetMind Live Copilot - Popup JS
// Communicates with background worker

document.addEventListener('DOMContentLoaded', () => {
  const connectBtn = document.getElementById('connectBtn');
  const disconnectBtn = document.getElementById('disconnectBtn');
  const authStatusEl = document.getElementById('authStatus');
  const captureStatusEl = document.getElementById('captureStatus');

  async function loadAuthState() {
    try {
      const data = await chrome.storage.local.get(['meetmind_auth']);
      if (data.meetmind_auth) {
        authStatusEl.textContent = 'Signed in';
        connectBtn.disabled = false;
        disconnectBtn.disabled = true;
      } else {
        authStatusEl.textContent = 'Not signed in';
        connectBtn.disabled = true;
        disconnectBtn.disabled = true;
      }
    } catch (e) {
      authStatusEl.textContent = 'Error loading auth';
    }
  }

  async function loadCaptureState() {
    try {
      const data = await chrome.storage.local.get(['meetmind_capture']);
      const captured = data.meetmind_capture || false;
      if (captured) {
        captureStatusEl.textContent = 'Recording...';
        connectBtn.disabled = true;
        disconnectBtn.disabled = false;
      } else {
        captureStatusEl.textContent = 'Not recording';
      }
    } catch (e) {
      console.error('Failed to load capture state:', e);
    }
  }

  async function refreshUI() {
    await loadAuthState();
    await loadCaptureState();
  }

  // Start capture session
  connectBtn.addEventListener('click', async () => {
    const meetingUrl = prompt('Enter meeting URL:', 'https://zoom.us/j/1234567890');
    if (!meetingUrl) return;

    const platform = prompt('Enter platform (zoom|teams|google):', 'zoom');
    if (!platform) return;

    try {
      chrome.runtime.sendMessage({ type: 'CAPTURE_START', meetingUrl, platform });
    } catch (err) {
      console.error('Failed to start capture:', err);
    }
  });

  // Stop capture
  disconnectBtn.addEventListener('click', async () => {
    try {
      chrome.runtime.sendMessage({ type: 'CAPTURE_STOP' });
    } catch (err) {
      console.error('Failed to stop capture:', err);
    }
  });

  // Listen for capture state changes
  chrome.runtime.onMessage.addListener((message) => {
    if (message.type === 'CAPTURE_STARTED') {
      captureStatusEl.textContent = 'Recording...';
      connectBtn.disabled = true;
      disconnectBtn.disabled = false;
    } else if (message.type === 'CAPTURE_STOPPED') {
      captureStatusEl.textContent = 'Not recording';
      connectBtn.disabled = false;
      disconnectBtn.disabled = true;
    }
  });

  refreshUI();
});