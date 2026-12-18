// MeetMind Live Copilot - Capture Content Script
// Injected into meeting tabs. Uses TabCapture API to capture tab audio.

let mediaRecorder = null;
let audioStream = null;
let ws = null;
let sessionId = null;
let isCapturing = false;

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'START_CAPTURE') {
    sessionId = message.sessionId;
    startCapture(sessionId).then(() => sendResponse({ success: true })).catch(e => sendResponse({ error: e.message }));
    return true;
  }

  if (message.type === 'STOP_CAPTURE') {
    stopCapture().then(() => sendResponse({ success: true })).catch(e => sendResponse({ error: e.message }));
    return true;
  }

  if (message.type === 'GET_STATUS') {
    sendResponse({ isCapturing });
    return true;
  }
});

async function startCapture(sessionId) {
  if (isCapturing) return;

  try {
    // Capture tab audio (requires user gesture/extension permission)
    audioStream = await chrome.tabCapture.capture({
      audio: true,
      video: false
    });

    if (!audioStream) {
      throw new Error('Failed to capture tab audio. User gesture may be required.');
    }

    // Create MediaRecorder
    mediaRecorder = new MediaRecorder(audioStream, {
      mimeType: 'audio/webm;codecs=opus'
    });

    // Connect to backend WebSocket
    ws = new WebSocket(`ws://localhost:8001/ws/live-capture/${sessionId}`);

    ws.onopen = () => {
      console.log('Capture WebSocket connected for session:', sessionId);
    };

    ws.onerror = (error) => {
      console.error('Capture WebSocket error:', error);
    };

    ws.onclose = () => {
      console.log('Capture WebSocket closed');
      ws = null;
    };

    // Send audio data
    mediaRecorder.ondataavailable = (event) => {
      if (event.data.size > 0 && ws && ws.readyState === WebSocket.OPEN) {
        ws.send(event.data);
      }
    };

    // Start recording in small chunks
    mediaRecorder.start(100); // 100ms chunks
    isCapturing = true;

    // Notify background that capture started
    chrome.runtime.sendMessage({ type: 'CAPTURE_STARTED', sessionId });

  } catch (error) {
    console.error('Failed to start capture:', error);
    throw error;
  }
}

async function stopCapture() {
  if (!isCapturing) return;

  try {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      mediaRecorder.stop();
      mediaRecorder = null;
    }

    if (audioStream) {
      audioStream.getTracks().forEach(track => track.stop());
      audioStream = null;
    }

    if (ws) {
      ws.close();
      ws = null;
    }

    isCapturing = false;
    sessionId = null;

    // Notify background that capture stopped
    chrome.runtime.sendMessage({ type: 'CAPTURE_STOPPED' });

  } catch (error) {
    console.error('Failed to stop capture:', error);
    throw error;
  }
}
