// MeetMind Live Copilot - Side Panel JS
// Routes capture through the MV3 background service worker and displays live transcripts.

const statusEl = document.getElementById('status');
const toggleBtn = document.getElementById('toggleCapture');
const transcriptEl = document.getElementById('transcript');

let captureActive = false;

async function syncState() {
  try {
    const resp = await chrome.runtime.sendMessage({ type: 'CAPTURE_STATUS' });
    captureActive = Boolean(resp?.captureActive);
    statusEl.textContent = captureActive ? 'Recording & transcribing...' : 'Not recording';
    toggleBtn.textContent = captureActive ? 'Stop & Classify Tasks' : 'Start Recording Active Tab';
    if (Array.isArray(resp?.recentTranscript)) {
      transcriptEl.innerHTML = '';
      for (const entry of resp.recentTranscript) {
        appendTranscript(entry.speaker, entry.text, true);
      }
    }
  } catch (e) {
    console.error('Failed to sync state:', e);
  }
}

toggleBtn.addEventListener('click', async () => {
  if (captureActive) {
    statusEl.textContent = 'Saving transcript & classifying tasks...';
    toggleBtn.disabled = true;
    const resp = await chrome.runtime.sendMessage({ type: 'CAPTURE_STOP' });
    toggleBtn.disabled = false;
    captureActive = false;
    const mid = resp?.result?.meeting_id;
    if (mid) {
      statusEl.innerHTML = `Saved! <a href="http://localhost:3000/meetings/${mid}" target="_blank" style="color:#60a5fa">Open meeting & tasks →</a>`;
    } else {
      statusEl.textContent = 'Stopped (no speech captured)';
    }
    toggleBtn.textContent = 'Start Recording Active Tab';
  } else {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) {
      statusEl.textContent = 'No active tab found';
      return;
    }
    let platform = 'other';
    if (tab.url?.includes('meet.google.com')) platform = 'google';
    else if (tab.url?.includes('zoom.us')) platform = 'zoom';
    else if (tab.url?.includes('teams.microsoft.com')) platform = 'teams';

    toggleBtn.disabled = true;
    const resp = await chrome.runtime.sendMessage({
      type: 'CAPTURE_START',
      meetingUrl: tab.url || '',
      platform,
      tabId: tab.id,
    });
    toggleBtn.disabled = false;
    if (resp?.success) {
      captureActive = true;
      transcriptEl.innerHTML = '';
      statusEl.textContent = 'Recording & transcribing...';
      toggleBtn.textContent = 'Stop & Classify Tasks';
    } else {
      statusEl.textContent = resp?.error || 'Failed to start capture';
    }
  }
});

chrome.runtime.onMessage.addListener((message) => {
  if (message.type === 'TRANSCRIPT_UPDATE' && message.payload?.type === 'transcript') {
    const { speaker, text, is_final } = message.payload;
    if (text) appendTranscript(speaker || 'Speaker 1', text, is_final !== false);
  }
  if (message.type === 'CAPTURE_STARTED' || message.type === 'CAPTURE_STOPPED') {
    syncState();
  }
});

function appendTranscript(speaker, text, isFinal = true) {
  const entry = document.createElement('div');
  entry.style.marginBottom = '8px';
  entry.style.padding = '8px';
  entry.style.borderRadius = '6px';
  entry.style.fontSize = '12px';
  entry.style.backgroundColor = isFinal ? 'rgba(59, 130, 246, 0.12)' : 'rgba(234, 179, 8, 0.1)';
  const strong = document.createElement('strong');
  strong.textContent = `${speaker}: `;
  entry.appendChild(strong);
  entry.appendChild(document.createTextNode(text));
  transcriptEl.prepend(entry);
}

syncState();
