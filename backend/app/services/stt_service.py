"""MeetMind Speech-to-Text Service
High-sensitivity real-time transcription using local faster-whisper.
Includes server-side AGC normalization + ultra-low VAD threshold + no-VAD fallback
so even quiet voices and whispers are captured reliably."""

import asyncio
import io
import logging
import os
import re
import tempfile
import time
import wave
from typing import AsyncGenerator, Optional, List, Dict

import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    logger.warning("faster-whisper not installed. STT will use fallback message.")

# Common Whisper hallucinations produced on near-silence when sensitivity is cranked up
_HALLUCINATION_PATTERNS = [
    re.compile(r"^\s*(thank you for watching|thanks for watching|please subscribe|subscribe to|subtitles by|captions by|amara\.org|you)\s*[.!?]*\s*$", re.I),
    re.compile(r"^[\s.,!?…\-–—]+$"),
]


def _is_hallucination(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return True
    for pat in _HALLUCINATION_PATTERNS:
        if pat.match(t):
            return True
    return False


def _amplify_wav_bytes(audio_data: bytes, target_peak: float = 0.88, max_gain: float = 35.0) -> tuple[bytes, float, float]:
    """
    Apply DC removal, ~80Hz high-pass filter, and AGC peak normalization to PCM16 WAV bytes.
    Returns (processed_wav_bytes, rms, peak).
    """
    if audio_data[:4] != b"RIFF":
        return audio_data, 1.0, 1.0
    try:
        with wave.open(io.BytesIO(audio_data), "rb") as wf:
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())

        if sampwidth != 2 or not raw_frames:
            return audio_data, 0.0, 0.0

        samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)

        if samples.size == 0:
            return audio_data, 0.0, 0.0

        # Remove DC offset
        samples = samples - np.mean(samples)

        # Gentle high-pass (~80Hz) using fast first-order difference smoothing
        if samples.size > 16:
            smoothed = np.convolve(samples, np.ones(12, dtype=np.float32) / 12.0, mode="same")
            samples = samples - 0.18 * smoothed

        rms = float(np.sqrt(np.mean(samples * samples)))
        peak = float(np.max(np.abs(samples)))

        if peak < 0.00004 or rms < 0.000025:
            return audio_data, rms, peak

        gain = min(max_gain, max(1.0, target_peak / peak))
        boosted = samples * gain
        # Soft tanh limiter avoids harsh distortion on loud peaks while lifting whispers
        boosted = np.where(np.abs(boosted) > 0.9, np.tanh(boosted), boosted)
        pcm16 = np.clip(boosted * 32767.0, -32768, 32767).astype(np.int16)

        out_buf = io.BytesIO()
        with wave.open(out_buf, "wb") as out_wf:
            out_wf.setnchannels(1)
            out_wf.setsampwidth(2)
            out_wf.setframerate(framerate)
            out_wf.writeframes(pcm16.tobytes())
        return out_buf.getvalue(), rms, peak
    except Exception as e:
        logger.debug(f"WAV normalization skipped: {e}")
        return audio_data, 1.0, 1.0


class STTService:
    """High-sensitivity real-time speech-to-text transcription using local Whisper."""

    def __init__(
        self,
        model_size: str = None,
        language: str = None,
        device: str = None,
        compute_type: str = None,
    ):
        self.model_size = model_size or settings.WHISPER_MODEL_SIZE
        self.language = language or "en"
        self.device = device or settings.WHISPER_DEVICE
        self.compute_type = compute_type or settings.WHISPER_COMPUTE_TYPE
        self.model = None
        self._init_lock = False
        if os.environ.get("PRELOAD_WHISPER", "").lower() in ("1", "true", "yes"):
            self._ensure_model()

    def _ensure_model(self):
        if self.model is not None or self._init_lock:
            return
        if not WHISPER_AVAILABLE:
            logger.warning("faster-whisper not installed")
            return
        self._init_lock = True
        try:
            self.model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            logger.info(
                f"Loaded faster-whisper model: {self.model_size} on {self.device} ({self.compute_type})"
            )
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            self.model = None
        finally:
            self._init_lock = False

    def _run_whisper(self, file_path: str, use_vad: bool = True) -> str:
        kwargs = dict(
            language=self.language,
            beam_size=3,
            temperature=0.0,
            no_speech_threshold=0.95,
            log_prob_threshold=-1.8,
            compression_ratio_threshold=2.8,
            condition_on_previous_text=False,
        )
        if use_vad:
            kwargs["vad_filter"] = True
            # Ultra-sensitive VAD tuned for soft speech and whispers (default is 0.5)
            kwargs["vad_parameters"] = dict(
                threshold=0.10,
                min_speech_duration_ms=80,
                min_silence_duration_ms=250,
                speech_pad_ms=400,
            )
        else:
            kwargs["vad_filter"] = False

        segments, _info = self.model.transcribe(file_path, **kwargs)
        text = " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip()).strip()
        return text

    def transcribe_file_sync(self, file_path: str, rms_hint: float = 1.0) -> Optional[str]:
        """Synchronously transcribe an audio file with whisper-sensitive VAD + no-VAD fallback."""
        self._ensure_model()
        if not self.model:
            return None

        text = self._run_whisper(file_path, use_vad=True)
        # If VAD filtered out a quiet whisper, retry WITHOUT VAD so low voices aren't lost
        if _is_hallucination(text) and rms_hint >= 0.00008:
            text_novad = self._run_whisper(file_path, use_vad=False)
            if not _is_hallucination(text_novad):
                text = text_novad

        if _is_hallucination(text):
            return None
        return text

    def _transcribe_bytes_sync(self, audio_data: bytes, suffix: str = ".wav") -> Optional[str]:
        rms = 1.0
        if suffix == ".wav":
            audio_data, rms, peak = _amplify_wav_bytes(audio_data)
            if peak < 0.00004 or rms < 0.000025:
                return None

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(audio_data)
                tmp_path = tmp.name
            text = self.transcribe_file_sync(tmp_path, rms_hint=rms)
            if text:
                logger.info(f"Transcribed chunk (rms={rms:.5f}): {text[:80]}")
            return text
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    async def transcribe_chunk(self, audio_data: bytes, suffix: Optional[str] = None) -> Optional[str]:
        if not audio_data or len(audio_data) < 200:
            return None
        if suffix is None:
            if audio_data[:4] == b"RIFF":
                suffix = ".wav"
            elif audio_data[:4] == b"\x1a\x45\xdf\xa3":
                suffix = ".webm"
            elif audio_data[:4] == b"OggS":
                suffix = ".ogg"
            else:
                suffix = ".wav"
        try:
            return await asyncio.to_thread(self._transcribe_bytes_sync, audio_data, suffix)
        except Exception as e:
            logger.error(f"Chunk transcription error ({suffix}): {e}")
            return None

    async def transcribe_stream(
        self, audio_chunks: AsyncGenerator[bytes, None]
    ) -> AsyncGenerator[dict, None]:
        self._ensure_model()
        if not self.model:
            async for _chunk in audio_chunks:
                yield {
                    "type": "transcript",
                    "speaker": "System",
                    "text": "[Install faster-whisper for live audio transcription]",
                    "is_final": True,
                }
                return

        webm_header: Optional[bytes] = None
        webm_buffer = bytearray()
        webm_chunks = 0

        async for chunk in audio_chunks:
            if not chunk:
                continue

            if chunk[:4] == b"RIFF":
                text = await self.transcribe_chunk(chunk, suffix=".wav")
                if text:
                    yield {
                        "type": "transcript",
                        "speaker": "Speaker 1",
                        "text": text,
                        "is_final": True,
                    }
                continue

            if chunk[:4] == b"\x1a\x45\xdf\xa3" and webm_header is None:
                webm_header = bytes(chunk)
                webm_buffer.extend(chunk)
                webm_chunks += 1
                continue

            if webm_header is not None and len(webm_buffer) == 0:
                webm_buffer.extend(webm_header)
            webm_buffer.extend(chunk)
            webm_chunks += 1

            if len(webm_buffer) >= 48000 or webm_chunks >= 25:
                payload = bytes(webm_buffer)
                webm_buffer = bytearray()
                webm_chunks = 0
                text = await self.transcribe_chunk(payload, suffix=".webm")
                if text:
                    yield {
                        "type": "transcript",
                        "speaker": "Speaker 1",
                        "text": text,
                        "is_final": True,
                    }

        if webm_buffer:
            text = await self.transcribe_chunk(bytes(webm_buffer), suffix=".webm")
            if text:
                yield {
                    "type": "transcript",
                    "speaker": "Speaker 1",
                    "text": text,
                    "is_final": True,
                }


class TranscriptBuffer:
    """Manages transcript accumulation with speaker tracking."""

    def __init__(self):
        self.entries: List[Dict] = []

    def add_entry(self, speaker: str, text: str, is_final: bool = True):
        cleaned = (text or "").strip()
        if not cleaned or not is_final:
            return
        if self.entries and self.entries[-1]["text"] == cleaned and self.entries[-1]["speaker"] == speaker:
            return
        entry = {
            "speaker": speaker or "Speaker 1",
            "text": cleaned,
            "is_final": True,
            "timestamp": time.time(),
        }
        self.entries.append(entry)
        if len(self.entries) > 2000:
            self.entries = self.entries[-2000:]

    def get_recent(self, count: int = 50) -> list:
        return self.entries[-count:]

    def get_full_transcript(self) -> str:
        return "\n".join(f"{e['speaker']}: {e['text']}" for e in self.entries if e.get("is_final"))


stt_service = STTService()
transcript_buffers: Dict[str, TranscriptBuffer] = {}


def get_transcript_buffer(session_id: str) -> TranscriptBuffer:
    if session_id not in transcript_buffers:
        transcript_buffers[session_id] = TranscriptBuffer()
    return transcript_buffers[session_id]


def clear_transcript_buffer(session_id: str):
    transcript_buffers.pop(session_id, None)
