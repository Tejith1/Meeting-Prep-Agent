"""MeetMind Speech-to-Text Service
Handles real-time audio transcription using local faster-whisper (free, offline)"""

import asyncio
import logging
import tempfile
import os
from typing import AsyncGenerator, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    logger.warning("faster-whisper not installed. STT will use mock transcription.")


class STTService:
    """Real-time speech-to-text transcription service using local Whisper"""

    def __init__(self, model_size: str = None, language: str = None, device: str = None, compute_type: str = None):
        """
        Initialize Whisper model.
        model_size: tiny.en, base.en, small.en, medium.en, large-v3
        device: "cpu" or "cuda" (if GPU available)
        compute_type: "int8" (fastest, less accurate), "int8_float16", "float16" (GPU), "float32"
        """
        self.model_size = model_size or settings.WHISPER_MODEL_SIZE
        self.language = language or "en"
        self.device = device or settings.WHISPER_DEVICE
        self.compute_type = compute_type or settings.WHISPER_COMPUTE_TYPE
        self.model = None
        self._init_model()

    def _init_model(self):
        """Initialize faster-whisper model"""
        if WHISPER_AVAILABLE:
            try:
                self.model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type
                )
                logger.info(f"Loaded faster-whisper model: {self.model_size} on {self.device} ({self.compute_type})")
            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}")
                self.model = None
        else:
            logger.warning("Using mock STT - install faster-whisper for real transcription")

    async def transcribe_stream(self, audio_chunks: AsyncGenerator[bytes, None]) -> AsyncGenerator[dict, None]:
        """Transcribe streaming audio chunks. Uses file-based approach for streaming."""
        if not self.model:
            # Mock transcription for testing
            async for chunk in audio_chunks:
                await asyncio.sleep(0.1)
                yield {"type": "transcript", "speaker": "Speaker 1", "text": "[Transcription requires faster-whisper package]", "is_final": True}
            return

        # For streaming with local Whisper, we accumulate chunks and transcribe periodically
        # This is a simple approach - for production you'd want VAD + chunking
        audio_buffer = bytearray()
        chunk_count = 0

        async for chunk in audio_chunks:
            audio_buffer.extend(chunk)
            chunk_count += 1

            # Transcribe every ~5 chunks (~2-3 seconds of audio at typical bitrates)
            if chunk_count >= 5:
                try:
                    # Write buffer to temp file for Whisper
                    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
                        tmp.write(audio_buffer)
                        tmp_path = tmp.name

                    # Transcribe
                    segments, info = self.model.transcribe(
                        tmp_path,
                        language=self.language,
                        beam_size=5,
                        vad_filter=True,
                        vad_parameters=dict(min_silence_duration_ms=500)
                    )

                    text = " ".join([seg.text for seg in segments]).strip()

                    # Clean up temp file
                    try:
                        os.unlink(tmp_path)
                    except:
                        pass

                    if text:
                        # Note: Local Whisper doesn't do speaker diarization by default
                        # For diarization you'd need pyannote.audio integration
                        yield {
                            "type": "transcript",
                            "speaker": "Speaker 1",  # No diarization in basic setup
                            "text": text,
                            "is_final": True
                        }

                    # Reset buffer
                    audio_buffer = bytearray()
                    chunk_count = 0

                except Exception as e:
                    logger.error(f"Transcription error: {e}")
                    yield {
                        "type": "transcript",
                        "speaker": "System",
                        "text": f"[Transcription error: {str(e)}]",
                        "is_final": True
                    }
                    audio_buffer = bytearray()
                    chunk_count = 0

        # Process any remaining audio
        if audio_buffer:
            try:
                with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
                    tmp.write(audio_buffer)
                    tmp_path = tmp.name

                segments, info = self.model.transcribe(
                    tmp_path,
                    language=self.language,
                    beam_size=5,
                    vad_filter=True,
                )

                text = " ".join([seg.text for seg in segments]).strip()
                try:
                    os.unlink(tmp_path)
                except:
                    pass

                if text:
                    yield {
                        "type": "transcript",
                        "speaker": "Speaker 1",
                        "text": text,
                        "is_final": True
                    }
            except Exception as e:
                logger.error(f"Final transcription error: {e}")

    async def transcribe_chunk(self, audio_data: bytes) -> Optional[str]:
        """Transcribe a single audio chunk"""
        if not self.model:
            await asyncio.sleep(0.1)
            return "[Mock transcription]"

        try:
            with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
                tmp.write(audio_data)
                tmp_path = tmp.name

            segments, info = self.model.transcribe(
                tmp_path,
                language=self.language,
                beam_size=5,
            )

            text = " ".join([seg.text for seg in segments]).strip()
            try:
                os.unlink(tmp_path)
            except:
                pass

            return text if text else None

        except Exception as e:
            logger.error(f"Chunk transcription error: {e}")
            return None


class TranscriptBuffer:
    """Manages transcript accumulation with speaker tracking"""

    def __init__(self):
        self.entries = []
        self.current_speakers = {}

    def add_entry(self, speaker: str, text: str, is_final: bool):
        """Add a transcript entry"""
        entry = {
            "speaker": speaker,
            "text": text,
            "is_final": is_final,
            "timestamp": asyncio.get_event_loop().time()
        }

        if is_final:
            self.entries.append(entry)
            # Keep only last 500 entries
            if len(self.entries) > 500:
                self.entries = self.entries[-500:]

    def get_recent(self, count: int = 50) -> list:
        """Get recent transcript entries"""
        return self.entries[-count:]

    def get_full_transcript(self) -> str:
        """Get full transcript as formatted text"""
        lines = []
        for entry in self.entries:
            if entry["is_final"]:
                lines.append(f"{entry['speaker']}: {entry['text']}")
        return "\n".join(lines)


# Global instances
stt_service = STTService()
transcript_buffers = {}  # session_id -> TranscriptBuffer


def get_transcript_buffer(session_id: str) -> TranscriptBuffer:
    """Get or create transcript buffer for session"""
    if session_id not in transcript_buffers:
        transcript_buffers[session_id] = TranscriptBuffer()
    return transcript_buffers[session_id]


def clear_transcript_buffer(session_id: str):
    """Clear transcript buffer for session"""
    transcript_buffers.pop(session_id, None)