import os
import logging
import fitz  # pymupdf
from docx import Document
from typing import Optional

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS = {".txt", ".md", ".vtt", ".srt", ".csv"}
DOC_EXTENSIONS = {".pdf", ".docx"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".webm", ".m4a", ".ogg", ".flac"}


class TranscriptProcessor:
    def __init__(self, upload_dir: str = "uploads"):
        self.upload_dir = upload_dir
        os.makedirs(upload_dir, exist_ok=True)

    def validate_file(self, filename: str, content_type: Optional[str], file_size: int) -> tuple[bool, Optional[str]]:
        allowed_extensions = TEXT_EXTENSIONS | DOC_EXTENSIONS | AUDIO_EXTENSIONS

        _, ext = os.path.splitext((filename or "").lower())
        if ext not in allowed_extensions:
            return False, f"File extension '{ext}' not allowed. Allowed: {', '.join(sorted(allowed_extensions))}"

        max_size = 50 * 1024 * 1024 if ext in AUDIO_EXTENSIONS else 10 * 1024 * 1024
        if file_size <= 0:
            return False, "File is empty"
        if file_size > max_size:
            return False, f"File size exceeds {max_size // (1024*1024)}MB limit"

        return True, None

    def save_file(self, file_content: bytes, filename: str) -> str:
        _, ext = os.path.splitext(filename or "transcript.txt")
        safe_filename = f"{os.urandom(16).hex()}{ext.lower()}"
        file_path = os.path.join(self.upload_dir, safe_filename)
        with open(file_path, "wb") as f:
            f.write(file_content)
        return file_path

    def is_audio_file(self, filename: str, content_type: Optional[str] = None) -> bool:
        _, ext = os.path.splitext((filename or "").lower())
        if ext in AUDIO_EXTENSIONS:
            return True
        if content_type and content_type.startswith("audio/"):
            return True
        return False

    def extract_text(self, file_path: str, file_type: Optional[str] = None) -> str:
        ext = os.path.splitext(file_path.lower())[1]
        if ext in TEXT_EXTENSIONS or file_type == "text/plain":
            return self._extract_txt(file_path)
        elif ext == ".pdf" or file_type == "application/pdf":
            return self._extract_pdf(file_path)
        elif ext == ".docx" or file_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            return self._extract_docx(file_path)
        elif ext in AUDIO_EXTENSIONS or (file_type and file_type.startswith("audio/")):
            return self._extract_audio(file_path)
        else:
            # Fallback attempt to read as UTF-8 text
            try:
                return self._extract_txt(file_path)
            except Exception:
                raise ValueError(f"Unsupported file type: {file_type or ext}")

    def _extract_txt(self, file_path: str) -> str:
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                with open(file_path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        raise ValueError("Unable to decode text file")

    def _extract_pdf(self, file_path: str) -> str:
        try:
            doc = fitz.open(file_path)
            text_parts = [page.get_text() for page in doc]
            doc.close()
            return "\n".join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to extract text from PDF: {str(e)}")

    def _extract_docx(self, file_path: str) -> str:
        try:
            doc = Document(file_path)
            text_parts = [para.text for para in doc.paragraphs]
            return "\n".join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to extract text from DOCX: {str(e)}")

    def _extract_audio(self, file_path: str) -> str:
        from app.services.stt_service import stt_service
        text = stt_service.transcribe_file_sync(file_path)
        if not text:
            raise ValueError("Could not transcribe speech from audio file")
        return text

    def delete_file(self, file_path: str) -> bool:
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                return True
        except Exception:
            pass
        return False


transcript_processor = TranscriptProcessor()
