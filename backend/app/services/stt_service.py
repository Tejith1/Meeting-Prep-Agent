"""MeetMind Speech-to-Text Service
Handles real-time audio transcription using Google Cloud Speech-to-Text"""

import asyncio
import logging
from typing import AsyncGenerator, Optional
import io

logger = logging.getLogger(__name__)

try:
    from google.cloud import speech_v1p1beta1 as speech
    GOOGLE_SPEECH_AVAILABLE = True
except ImportError:
    GOOGLE_SPEECH_AVAILABLE = False
    logger.warning("google-cloud-speech not installed. STT will use mock transcription.")


class STTService:
    """Real-time speech-to-text transcription service"""

    def __init__(self, language_code: str = "en-US"):
        self.language_code = language_code
        self.client = None
        self._init_client()

    def _init_client(self):
        """Initialize Google Cloud Speech client"""
        if GOOGLE_SPEECH_AVAILABLE:
            try:
                self.client = speech.SpeechAsyncClient()
                logger.info("Google Cloud Speech client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Speech client: {e}")
                self.client = None
        else:
            logger.warning("Using mock STT - install google-cloud-speech for real transcription")

    async def transcribe_stream(self, audio_chunks: AsyncGenerator[bytes, None]) -> AsyncGenerator[dict, None]:
        """Transcribe streaming audio chunks with speaker diarization"""
        if not self.client:
            # Mock transcription for testing
            async for chunk in audio_chunks:
                await asyncio.sleep(0.1)
                yield {"type": "transcript", "speaker": "Speaker 1", "text": "[Transcription requires google-cloud-speech package]", "is_final": True}
            return

        # Configure streaming recognition with speaker diarization
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.WEBM_OPUS,
            sample_rate_hertz=48000,
            language_code=self.language_code,
            enable_automatic_punctuation=True,
            enable_speaker_diarization=True,
            diarization_speaker_count=4,  # Support up to 4 speakers
            model="latest_long",
        )

        streaming_config = speech.StreamingRecognitionConfig(
            config=config,
            interim_results=True,
        )

        async def request_generator():
            # Send initial config
            yield speech.StreamingRecognizeRequest(streaming_config=streaming_config)
            # Send audio chunks
            async for chunk in audio_chunks:
                yield speech.StreamingRecognizeRequest(audio_content=chunk)

        try:
            responses = await self.client.streaming_recognize(request_generator())

            async for response in responses:
                if not response.results:
                    continue

                result = response.results[0]
                if not result.alternatives:
                    continue

                transcript = result.alternatives[0].transcript
                speaker_tag = getattr(result.alternatives[0], 'speaker_tag', None)

                if result.is_final:
                    # Final result - yield with speaker info if available
                    speaker = f"Speaker {speaker_tag}" if speaker_tag else "Participant"
                    yield {
                        "type": "transcript",
                        "speaker": speaker,
                        "text": transcript,
                        "is_final": True
                    }
                else:
                    # Interim result for real-time display
                    speaker = f"Speaker {speaker_tag}" if speaker_tag else "Participant"
                    yield {
                        "type": "transcript",
                        "speaker": speaker,
                        "text": transcript,
                        "is_final": False
                    }

        except Exception as e:
            logger.error(f"Streaming transcription error: {e}")
            yield {
                "type": "transcript",
                "speaker": "System",
                "text": f"[Transcription error: {str(e)}]",
                "is_final": True
            }

    async def transcribe_chunk(self, audio_data: bytes) -> Optional[str]:
        """Transcribe a single audio chunk (for simpler usage)"""
        if not self.client:
            await asyncio.sleep(0.1)
            return "[Mock transcription]"

        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.WEBM_OPUS,
            sample_rate_hertz=48000,
            language_code=self.language_code,
            enable_automatic_punctuation=True,
        )

        audio = speech.RecognitionAudio(content=audio_data)

        try:
            response = await self.client.recognize(config=config, audio=audio)
            if response.results:
                return response.results[0].alternatives[0].transcript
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