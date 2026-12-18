// MeetMind Live Copilot - Side Panel JS
// Displays live transcript and AI assistance from the backend WebSocket.

let ws = null;
let sessionId = null;
let captureActive = false;

const statusEl = document.getElementById('status');
const toggleBtn = document.getElementById('toggleCapture');
const transcriptEl = document.getElementById('transcript');

toggleBtn.addEventListener('click', async () => {
  if (captureActive) {
    stopCapture();
  } else {
    const meetingUrl = prompt('Enter meeting URL:');
    const platform = prompt('Enter platform (zoom|teams|google):', 'zoom');
    if (meetingUrl && platform) {
      startCapture(meetingUrl, platform);
    }
  }
});

async function startCapture(meetingUrl, platform) {
  try {
    const resp = await fetch('http://localhost:8001/api/v1/live-capture/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ meeting_url: meetingUrl, platform }),
    });
    const data = await resp.json();
    sessionId = data.session_id;
    captureActive = true;
    statusEl.textContent = 'Recording...';
    toggleBtn.textContent = 'Stop Recording';
    connectWebSocket(sessionId);
  } catch (e) {
    console.error('Failed to start capture:', e);
    statusEl.textContent = 'Failed to start';
  }
}

async function stopCapture() {
  disconnectWebSocket();
  if (sessionId) {
    try {
      await fetch(`http://localhost:8001/api/v1/live-capture/${sessionId}/stop`, {
        method: 'POST',
      });
    } catch (e) {
      console.error('Failed to stop capture:', e);
    }
  }
  sessionId = null;
  captureActive = false;
  statusEl.textContent = 'Not connected';
  toggleBtn.textContent = 'Start Recording';
}

function connectWebSocket(sessionId) {
  ws = new WebSocket(`ws://localhost:8001/ws/live-capture/${sessionId}`);
  ws.onopen = () => {
    console.log('WebSocket connected');
  };
  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === 'transcript') {
        appendTranscript(msg.speaker, msg.text, msg.is_final !== false);
      } else if (msg.type === 'transcript_history') {
        // Handle full transcript history
        const lines = msg.text.split('\n');
        lines.forEach(line => {
          if (line.trim()) {
            const parts = line.split(': ');
            if (parts.length >= 2) {
              appendTranscript(parts[0], parts.slice(1).join(': '), true);
            }
          }
        });
      }
    } catch (e) {
      console.error('Failed to parse message:', e);
    }
  };
  ws.onclose = () => {
    console.log('WebSocket closed');
    ws = null;
  };
}

function disconnectWebSocket() {
  if (ws) {
    ws.close();
    ws = null;
  }
}

function appendTranscript(speaker, text, isFinal = true) {
  const entry = document.createElement('div');
  entry.style.marginBottom = '8px';
  entry.style.padding = '8px';
  entry.style.borderRadius = '4px';

  // Style based on speaker and final status
  if (!isFinal) {
    entry.style.opacity = '0.7';
    entry.style.fontStyle = 'italic';
    entry.style.backgroundColor = 'rgba(255, 255, 0, 0.1)';
  } else if (speaker === 'System') {
    entry.style.color = '#ffaa00';
    entry.style.backgroundColor = 'rgba(255, 170, 0, 0.1)';
  } else if (speaker.startsWith('Speaker')) {
    entry.style.backgroundColor = 'rgba(0, 170, 255, 0.1)';
  } else {
    entry.style.backgroundColor = 'rgba(0, 255, 170, 0.1)';
  }

  entry.innerHTML = `<strong>${speaker}:</strong> ${text}`;
  transcriptEl.prepend(entry);

  // Scroll to top (newest)
  transcriptEl.scrollTop = 0;
}
