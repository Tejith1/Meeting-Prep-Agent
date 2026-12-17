import os
import fitz  # pymupdf
from docx import Document
from typing import Optional
from app.core.config import settings


class TranscriptProcessor:
    def __init__(self, upload_dir: str = "uploads"):
        self.upload_dir = upload_dir
        os.makedirs(upload_dir, exist_ok=True)

    def validate_file(self, filename: str, content_type: str, file_size: int) -> tuple[bool, Optional[str]]:
        allowed_extensions = {".txt", ".pdf", ".docx"}
        allowed_mime_types = {
            "text/plain",
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }

        _, ext = os.path.splitext(filename.lower())
        if ext not in allowed_extensions:
            return False, f"File extension '{ext}' not allowed. Allowed: {allowed_extensions}"

        if content_type not in allowed_mime_types:
            return False, f"MIME type '{content_type}' not allowed"

        max_size = 10 * 1024 * 1024  # 10MB
        if file_size > max_size:
            return False, f"File size exceeds {max_size // (1024*1024)}MB limit"

        return True, None

    def save_file(self, file_content: bytes, filename: str) -> str:
        _, ext = os.path.splitext(filename)
        safe_filename = f"{os.urandom(16).hex()}{ext}"
        file_path = os.path.join(self.upload_dir, safe_filename)
        with open(file_path, "wb") as f:
            f.write(file_content)
        return file_path

    def extract_text(self, file_path: str, file_type: str) -> str:
        if file_type == "text/plain" or file_path.endswith(".txt"):
            return self._extract_txt(file_path)
        elif file_type == "application/pdf" or file_path.endswith(".pdf"):
            return self._extract_pdf(file_path)
        elif file_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or file_path.endswith(".docx"):
            return self._extract_docx(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    def _extract_txt(self, file_path: str) -> str:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    def _extract_pdf(self, file_path: str) -> str:
        try:
            doc = fitz.open(file_path)
            text_parts = []
            for page in doc:
                text_parts.append(page.get_text())
            doc.close()
            return "\n".join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to extract text from PDF: {str(e)}")

    def _extract_docx(self, file_path: str) -> str:
        try:
            doc = Document(file_path)
            text_parts = []
            for para in doc.paragraphs:
                text_parts.append(para.text)
            return "\n".join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to extract text from DOCX: {str(e)}")

    def delete_file(self, file_path: str) -> bool:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
        except Exception:
            pass
        return False


transcript_processor = TranscriptProcessor()