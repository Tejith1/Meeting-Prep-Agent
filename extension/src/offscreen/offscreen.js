// MeetMind Live Copilot - MV3 Offscreen Document
// Captures tab audio (plus optional mic), encodes self-contained 16kHz mono WAV chunks,
// and streams them over WebSocket to the MeetMind FastAPI backend.

let audioContext = null;
let tabStream = null;
let micStream = null;
let processorNode = null;
let ws = null;
let sampleBuffer = [];
let bufferedLength = 0;
let isCapturing = false;
let currentSessionId = null;

const TARGET_SAMPLE_RATE = 16000;
const CHUNK_SECONDS = 4;
const TARGET_SAMPLES = TARGET_SAMPLE_RATE * CHUNK_SECONDS;

function downsample(float32Buffer, inputRate, outputRate) {
  if (inputRate === outputRate) return float32Buffer;
  const ratio = inputRate / outputRate;
  const newLength = Math.round(float32Buffer.length / ratio);
  const result = new Float32Array(newLength);
  let offsetResult = 0;
  let offsetBuffer = 0;
  while (offsetResult < result.length) {
    const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
    let accum = 0;
    let count = 0;
    for (let i = offsetBuffer; i < nextOffsetBuffer && i < float32Buffer.length; i++) {
      accum += float32Buffer[i];
      count++;
    }
    result[offsetResult] = count > 0 ? accum / count : 0;
    offsetResult++;
    offsetBuffer = nextOffsetBuffer;
  }
  return result;
}

function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);

  const writeString = (offset, str) => {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeString(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(8, 'WAVE');
  writeString(12, 'fmt ');
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // Byte rate
  view.setUint16(32, 2, true); // Block align
  view.setUint16(34, 16, true); // Bits per sample
  writeString(36, 'data');
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return buffer;
}

function flushSamples() {
  if (bufferedLength === 0 || !ws || ws.readyState !== WebSocket.OPEN) {
    sampleBuffer = [];
    bufferedLength = 0;
    return;
  }
  const merged = new Float32Array(bufferedLength);
  let pos = 0;
  for (const arr of sampleBuffer) {
    merged.set(arr, pos);
    pos += arr.length;
  }
  sampleBuffer = [];
  bufferedLength = 0;

  // Skip near-silent chunks to save CPU
  let energy = 0;
  for (let i = 0; i < merged.length; i++) energy += merged[i] * merged[i];
  const rms = Math.sqrt(energy / merged.length);
  if (rms < 0.002) return;

  const wavBuffer = encodeWav(merged, TARGET_SAMPLE_RATE);
  ws.send(wavBuffer);
}

async function startCapture({ streamId, sessionId, wsBaseUrl }) {
  if (isCapturing) {
    await stopCapture();
  }
  currentSessionId = sessionId;

  tabStream = await navigator.mediaDevices.getUserMedia({
    audio: {
      mandatory: {
        chromeMediaSource: 'tab',
        chromeMediaSourceId: streamId,
      },
    },
    video: false,
  });

  audioContext = new AudioContext();
  const tabSource = audioContext.createMediaStreamSource(tabStream);
  // Keep tab audio audible to the user during the meeting/call!
  tabSource.connect(audioContext.destination);

  const mixer = audioContext.createGain();
  tabSource.connect(mixer);

  // Optionally mix microphone if available (captures user's own voice too)
  try {
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    const micSource = audioContext.createMediaStreamSource(micStream);
    micSource.connect(mixer);
  } catch {
    // Mic permission optional in offscreen doc; tab audio still works
  }

  processorNode = audioContext.createScriptProcessor(4096, 1, 1);
  mixer.connect(processorNode);
  processorNode.connect(audioContext.destination);

  ws = new WebSocket(`${wsBaseUrl || 'ws://localhost:8000'}/ws/live-capture/${sessionId}`);
  ws.binaryType = 'arraybuffer';

  ws.onopen = () => {
    console.log('Offscreen capture WebSocket connected:', sessionId);
  };
  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      chrome.runtime.sendMessage({ type: 'LIVE_TRANSCRIPT_EVENT', payload: msg }).catch(() => {});
    } catch {}
  };
  ws.onerror = (err) => {
    console.error('Offscreen WebSocket error:', err);
  };

  processorNode.onaudioprocess = (event) => {
    if (!isCapturing) return;
    const input = event.inputBuffer.getChannelData(0);
    const down = downsample(new Float32Array(input), audioContext.sampleRate, TARGET_SAMPLE_RATE);
    sampleBuffer.push(down);
    bufferedLength += down.length;
    if (bufferedLength >= TARGET_SAMPLES) {
      flushSamples();
    }
  };

  isCapturing = true;
  chrome.runtime.sendMessage({ type: 'CAPTURE_STARTED', sessionId }).catch(() => {});
}

async function stopCapture() {
  if (!isCapturing && !audioContext && !ws) return;
  isCapturing = false;

  try {
    flushSamples();
  } catch {}

  if (processorNode) {
    try { processorNode.disconnect(); } catch {}
    processorNode = null;
  }
  if (tabStream) {
    tabStream.getTracks().forEach((t) => t.stop());
    tabStream = null;
  }
  if (micStream) {
    micStream.getTracks().forEach((t) => t.stop());
    micStream = null;
  }
  if (audioContext) {
    try { await audioContext.close(); } catch {}
    audioContext = null;
  }
  if (ws) {
    try { ws.close(); } catch {}
    ws = null;
  }
  currentSessionId = null;
  sampleBuffer = [];
  bufferedLength = 0;
  chrome.runtime.sendMessage({ type: 'CAPTURE_STOPPED' }).catch(() => {});
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.type === 'OFFSCREEN_START_CAPTURE') {
    startCapture(message)
      .then(() => sendResponse({ success: true }))
      .catch((err) => {
        console.error('Offscreen startCapture failed:', err);
        sendResponse({ success: false, error: err.message });
      });
    return true;
  }
  if (message.type === 'OFFSCREEN_STOP_CAPTURE') {
    stopCapture()
      .then(() => sendResponse({ success: true }))
      .catch((err) => sendResponse({ success: false, error: err.message }));
    return true;
  }
  if (message.type === 'OFFSCREEN_STATUS') {
    sendResponse({ isCapturing, sessionId: currentSessionId });
    return true;
  }
});
