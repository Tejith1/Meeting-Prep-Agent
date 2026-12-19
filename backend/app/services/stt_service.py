"""MeetMind Speech-to-Text Service
Handles real-time audio transcription using local faster-whisper (free, offline)."""

import asyncio
import logging
import os
import tempfile
import time
from typing import AsyncGenerator, Optional, List, Dict

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    logger.warning("faster-whisper not installed. STT will use fallback message.")


class STTService:
    """Real-time speech-to-text transcription service using local Whisper."""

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
        # Lazy-load model on first transcription so backend startup stays instant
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

    def transcribe_file_sync(self, file_path: str) -> Optional[str]:
        """Synchronously transcribe an audio file (WAV, WebM, MP3, M4A, OGG)."""
        self._ensure_model()
        if not self.model:
            return None
        segments, _info = self.model.transcribe(
            file_path,
            language=self.language,
            beam_size=1,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=400),
        )
        text = " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip()).strip()
        return text or None

    def _transcribe_bytes_sync(self, audio_data: bytes, suffix: str = ".wav") -> Optional[str]:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(audio_data)
                tmp_path = tmp.name
            return self.transcribe_file_sync(tmp_path)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    async def transcribe_chunk(self, audio_data: bytes, suffix: Optional[str] = None) -> Optional[str]:
        """Transcribe a single self-contained audio buffer off the event loop."""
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
        """
        Transcribe streaming audio chunks.
        - Self-contained WAV chunks (RIFF header): transcribed immediately per chunk.
        - Raw WebM chunks: remembers initial EBML header and prepends it for subsequent slices.
        """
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

            # Self-contained WAV chunk -> transcribe right away (no header corruption!)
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

            # WebM streaming fallback: preserve the first EBML init chunk
            if chunk[:4] == b"\x1a\x45\xdf\xa3" and webm_header is None:
                webm_header = bytes(chunk)
                webm_buffer.extend(chunk)
                webm_chunks += 1
                continue

            if webm_header is not None and len(webm_buffer) == 0:
                webm_buffer.extend(webm_header)
            webm_buffer.extend(chunk)
            webm_chunks += 1

            # Transcribe roughly every ~3-4s of accumulated WebM audio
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

        # Flush remaining WebM buffer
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
        # Deduplicate exact immediate repeats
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


# Global instances
stt_service = STTService()
transcript_buffers: Dict[str, TranscriptBuffer] = {}


def get_transcript_buffer(session_id: str) -> TranscriptBuffer:
    if session_id not in transcript_buffers:
        transcript_buffers[session_id] = TranscriptBuffer()
    return transcript_buffers[session_id]


def clear_transcript_buffer(session_id: str):
    transcript_buffers.pop(session_id, None)
