// MeetMind Live Copilot - Popup JS
// Communicates with background worker

document.addEventListener('DOMContentLoaded', () => {
  const loginForm = document.getElementById('loginForm');
  const tokenInput = document.getElementById('tokenInput');
  const authStatusEl = document.getElementById('authStatus');
  const captureStatusEl = document.getElementById('captureStatus');
  const connectBtn = document.getElementById('connectBtn');
  const disconnectBtn = document.getElementById('disconnectBtn');
  const logoutBtn = document.getElementById('logoutBtn');
  const authSection = document.getElementById('authSection');
  const captureSection = document.getElementById('captureSection');

  async function loadAuthState() {
    try {
      const response = await chrome.runtime.sendMessage({ type: 'AUTH_CHECK' });
      if (response.authenticated) {
        authStatusEl.textContent = 'Signed in';
        authSection.style.display = 'none';
        captureSection.style.display = 'block';
        connectBtn.disabled = false;
      } else {
        authStatusEl.textContent = 'Not signed in';
        authSection.style.display = 'block';
        captureSection.style.display = 'none';
      }
    } catch (e) {
      authStatusEl.textContent = 'Error';
    }
  }

  async function loadCaptureState() {
    try {
      const response = await chrome.runtime.sendMessage({ type: 'CAPTURE_STATUS' });
      const captured = response.captureActive;
      if (captured) {
        captureStatusEl.textContent = 'Recording...';
        connectBtn.disabled = true;
        disconnectBtn.disabled = false;
      } else {
        captureStatusEl.textContent = 'Not recording';
        connectBtn.disabled = false;
        disconnectBtn.disabled = true;
      }
    } catch (e) {
      console.error('Failed to load capture state:', e);
    }
  }

  // Handle Login
  loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const token = tokenInput.value.trim();
    if (!token) return;

    try {
      const response = await chrome.runtime.sendMessage({ type: 'AUTH_LOGIN', token });
      if (response.success) {
        await refreshUI();
      } else {
        alert('Login failed: ' + response.error);
      }
    } catch (e) {
      alert('Error: ' + e.message);
    }
  });

  // Handle Logout
  logoutBtn.addEventListener('click', async () => {
    await chrome.runtime.sendMessage({ type: 'AUTH_LOGOUT' });
    await refreshUI();
  });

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
      chrome.runtime.sendMessage({ type: 'CAPTURE_START', meetingUrl, platform }, (response) => {
          if (response.success) {
              refreshUI();
          } else {
              alert('Error: ' + response.error);
          }
      });
    } catch (err) {
      console.error('Failed to start capture:', err);
    }
  });

  // Stop capture
  disconnectBtn.addEventListener('click', async () => {
    try {
      chrome.runtime.sendMessage({ type: 'CAPTURE_STOP' }, (response) => {
        if (response.success) {
            refreshUI();
        }
      });
    } catch (err) {
      console.error('Failed to stop capture:', err);
    }
  });

  // Listen for capture state changes
  chrome.runtime.onMessage.addListener((message) => {
    if (message.type === 'CAPTURE_STARTED' || message.type === 'CAPTURE_STOPPED') {
      refreshUI();
    }
  });

  refreshUI();
});