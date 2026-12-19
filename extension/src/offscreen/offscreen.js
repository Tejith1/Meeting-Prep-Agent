// MeetMind Live Copilot - MV3 Offscreen Document
// High-sensitivity tab + mic audio capture with Automatic Gain Control (AGC)
// so even very quiet voices and whispers are captured cleanly.

let audioContext = null;
let tabStream = null;
let micStream = null;
let processorNode = null;
let ws = null;
let sampleBuffer = [];
let bufferedLength = 0;
let overlapTail = new Float32Array(0);
let isCapturing = false;
let currentSessionId = null;

const TARGET_SAMPLE_RATE = 16000;
const CHUNK_SECONDS = 4;
const OVERLAP_SECONDS = 0.6;
const TARGET_SAMPLES = TARGET_SAMPLE_RATE * CHUNK_SECONDS;
const OVERLAP_SAMPLES = Math.floor(TARGET_SAMPLE_RATE * OVERLAP_SECONDS);

// Ultra-low silence threshold so soft speech and whispers are never dropped
const MIN_RMS_THRESHOLD = 0.00003;
const TARGET_PEAK = 0.85;
const MAX_GAIN = 35.0;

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

// Gentle DC-block / high-pass filter so boosting whispers doesn't boost rumble/hum
function removeLowRumble(samples) {
  const out = new Float32Array(samples.length);
  let prevX = 0;
  let prevY = 0;
  const alpha = 0.968; // ~80Hz high-pass at 16kHz
  for (let i = 0; i < samples.length; i++) {
    const y = alpha * (prevY + samples[i] - prevX);
    prevX = samples[i];
    prevY = y;
    out[i] = y;
  }
  return out;
}

// Automatic Gain Control + soft tanh limiter so whispers become clear without clipping loud speech
function normalizeSamples(samples) {
  let sumSq = 0;
  let peak = 0;
  for (let i = 0; i < samples.length; i++) {
    const v = samples[i];
    sumSq += v * v;
    const a = Math.abs(v);
    if (a > peak) peak = a;
  }
  const rms = Math.sqrt(sumSq / Math.max(1, samples.length));
  if (rms < MIN_RMS_THRESHOLD || peak < 0.00005) {
    return { normalized: null, rms, peak, gain: 0 };
  }

  // Boost quiet voices/whispers aggressively, capped at MAX_GAIN
  const gain = Math.min(MAX_GAIN, Math.max(1.0, TARGET_PEAK / peak));
  const out = new Float32Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const amplified = samples[i] * gain;
    // Soft saturation prevents harsh clipping
    out[i] = Math.abs(amplified) > 0.9 ? Math.tanh(amplified) : amplified;
  }
  return { normalized: out, rms, peak, gain };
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
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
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

  const totalLen = overlapTail.length + bufferedLength;
  const merged = new Float32Array(totalLen);
  if (overlapTail.length > 0) {
    merged.set(overlapTail, 0);
  }
  let pos = overlapTail.length;
  for (const arr of sampleBuffer) {
    merged.set(arr, pos);
    pos += arr.length;
  }

  // Save tail for next overlapping chunk so whispered words aren't sliced mid-syllable
  if (merged.length > OVERLAP_SAMPLES) {
    overlapTail = merged.slice(merged.length - OVERLAP_SAMPLES);
  } else {
    overlapTail = merged.slice();
  }

  sampleBuffer = [];
  bufferedLength = 0;

  const cleaned = removeLowRumble(merged);
  const { normalized, rms, peak, gain } = normalizeSamples(cleaned);
  if (!normalized) return;

  console.debug(`[MeetMind AGC] rms=${rms.toFixed(5)} peak=${peak.toFixed(5)} gain=${gain.toFixed(1)}x`);
  const wavBuffer = encodeWav(normalized, TARGET_SAMPLE_RATE);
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

  if (!tabStream || tabStream.getAudioTracks().length === 0) {
    throw new Error('No audio track found in this tab. Make sure you are on the active Google Meet / Zoom / Teams call tab.');
  }

  audioContext = new AudioContext();
  if (audioContext.state === 'suspended') {
    try { await audioContext.resume(); } catch { }
  }

  const tabSource = audioContext.createMediaStreamSource(tabStream);
  // Keep tab audio audible to the user during the meeting/call
  tabSource.connect(audioContext.destination);

  const mixer = audioContext.createGain();
  mixer.gain.value = 1.5;

  const tabGain = audioContext.createGain();
  tabGain.gain.value = 2.0; // Pre-boost remote speakers
  tabSource.connect(tabGain);
  tabGain.connect(mixer);

  // Capture user mic WITHOUT aggressive noise suppression (which deletes whispers!)
  try {
    micStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: false,
        noiseSuppression: false,
        autoGainControl: true,
      },
      video: false,
    });
    const micSource = audioContext.createMediaStreamSource(micStream);
    const micGain = audioContext.createGain();
    micGain.gain.value = 2.5; // Extra sensitivity for low/whispered local voice
    micSource.connect(micGain);
    micGain.connect(mixer);
  } catch (micErr) {
    console.info('Mic capture unavailable in offscreen doc; capturing tab audio only:', micErr?.message);
  }

  // Keep processor running without feeding mic back to speakers
  processorNode = audioContext.createScriptProcessor(4096, 1, 1);
  mixer.connect(processorNode);
  const silentOut = audioContext.createGain();
  silentOut.gain.value = 0;
  processorNode.connect(silentOut);
  silentOut.connect(audioContext.destination);

  ws = new WebSocket(`${wsBaseUrl || 'ws://localhost:8000'}/ws/live-capture/${sessionId}`);
  ws.binaryType = 'arraybuffer';

  ws.onopen = () => {
    console.log('Offscreen high-sensitivity capture WebSocket connected:', sessionId);
  };
  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      chrome.runtime.sendMessage({ type: 'LIVE_TRANSCRIPT_EVENT', payload: msg }).catch(() => { });
    } catch { }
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
  chrome.runtime.sendMessage({ type: 'CAPTURE_STARTED', sessionId }).catch(() => { });
}

async function stopCapture() {
  if (!isCapturing && !audioContext && !ws) return;
  isCapturing = false;

  try {
    flushSamples();
  } catch { }

  if (processorNode) {
    try { processorNode.disconnect(); } catch { }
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
    try { await audioContext.close(); } catch { }
    audioContext = null;
  }
  if (ws) {
    try { ws.close(); } catch { }
    ws = null;
  }
  currentSessionId = null;
  sampleBuffer = [];
  bufferedLength = 0;
  overlapTail = new Float32Array(0);
  chrome.runtime.sendMessage({ type: 'CAPTURE_STOPPED' }).catch(() => { });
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
