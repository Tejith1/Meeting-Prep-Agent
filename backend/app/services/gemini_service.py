import google.generativeai as genai
from typing import List, Optional, Dict, Any
from app.core.config import settings
from app.schemas.schemas import StructuredSummary
import json
import logging
import re

logger = logging.getLogger(__name__)

genai.configure(api_key=settings.GEMINI_API_KEY)

# Normalize legacy/retired Gemini model names automatically
_MODEL_ALIASES = {
    "gemini-1.5-flash": "gemini-3.5-flash-lite",
    "models/gemini-1.5-flash": "gemini-3.5-flash-lite",
    "gemini-1.5-pro": "gemini-3.5-flash-lite",
    "models/gemini-1.5-pro": "gemini-3.5-flash-lite",
    "gemini-2.5-flash": "gemini-3.5-flash-lite",
    "models/gemini-2.5-flash": "gemini-3.5-flash-lite",
}
_EMBEDDING_ALIASES = {
    "models/embedding-001": "models/gemini-embedding-001",
    "embedding-001": "models/gemini-embedding-001",
    "models/text-embedding-004": "models/gemini-embedding-001",
}


def _strip_json_fences(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


class GeminiService:
    # Exposed so callers referencing gemini_service.GenerationConfig work
    GenerationConfig = genai.GenerationConfig

    def __init__(self):
        model_name = _MODEL_ALIASES.get(settings.GEMINI_MODEL, settings.GEMINI_MODEL)
        embed_name = _EMBEDDING_ALIASES.get(settings.GEMINI_EMBEDDING_MODEL, settings.GEMINI_EMBEDDING_MODEL)
        if model_name != settings.GEMINI_MODEL:
            logger.warning(f"Remapped legacy GEMINI_MODEL '{settings.GEMINI_MODEL}' -> '{model_name}'")
        if embed_name != settings.GEMINI_EMBEDDING_MODEL:
            logger.warning(f"Remapped legacy GEMINI_EMBEDDING_MODEL '{settings.GEMINI_EMBEDDING_MODEL}' -> '{embed_name}'")
        self.model_name = model_name
        self.model = genai.GenerativeModel(model_name)
        self.embedding_model = embed_name

    async def generate_json(self, prompt: str, temperature: float = 0.2) -> Dict[str, Any]:
        """Generate structured JSON from Gemini with markdown-fence cleanup and model fallback."""
        models_to_try = [self.model_name]
        for fallback in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest"):
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        last_err: Optional[Exception] = None
        for m_name in models_to_try:
            try:
                model = self.model if m_name == self.model_name else genai.GenerativeModel(m_name)
                response = await model.generate_content_async(
                    prompt,
                    generation_config=genai.GenerationConfig(
                        response_mime_type="application/json",
                        temperature=temperature,
                    ),
                )
                raw = _strip_json_fences(response.text)
                return json.loads(raw)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse Gemini JSON response from {m_name}: {e}")
                last_err = ValueError("AI returned invalid JSON")
            except Exception as e:
                logger.warning(f"Gemini generate_json failed with {m_name}: {e}")
                last_err = e
                err_str = str(e).lower()
                if "not found" not in err_str and "404" not in err_str and "not supported" not in err_str:
                    break
        raise last_err or RuntimeError("Gemini generation failed")

    async def generate_text(self, prompt: str, temperature: float = 0.4) -> str:
        """Generate plain text from Gemini."""
        response = await self.model.generate_content_async(
            prompt,
            generation_config=genai.GenerationConfig(temperature=temperature),
        )
        return response.text or ""

    def _get_summarization_prompt(self, transcript_text: str, meeting_title: Optional[str] = None) -> str:
        title_context = f"Meeting title: {meeting_title}\n\n" if meeting_title else ""
        return f"""{title_context}You are an expert meeting summarizer. Analyze the following transcript and produce a structured JSON summary.

TRANSCRIPT:
{transcript_text}

Return ONLY valid JSON with this exact structure:
{{
  "overview": "1-2 sentence high-level summary",
  "detailed_summary": "3-5 paragraph detailed narrative summary",
  "topics": [
    {{"title": "Topic name", "description": "What was discussed about this topic"}}
  ],
  "decisions": ["Specific decisions made"],
  "unresolved_questions": ["Questions left unanswered"],
  "key_takeaways": ["Key actionable insights"],
  "participants_mentioned": ["Names of people mentioned"]
}}

RULES:
- Never invent information not in the transcript
- Distinguish decisions from suggestions/discussions
- Return empty arrays when information is unavailable
- Preserve uncertainty - use "appears to", "mentioned", "discussed" not definitive statements
- Be specific and grounded in the transcript text"""

    async def generate_summary(
        self, transcript_text: str, meeting_title: Optional[str] = None
    ) -> StructuredSummary:
        prompt = self._get_summarization_prompt(transcript_text, meeting_title)
        try:
            result = await self.generate_json(prompt, temperature=0.3)
            return StructuredSummary(**result)
        except Exception as e:
            logger.error(f"Gemini summarization failed: {e}")
            raise

    async def generate_embedding(self, text: str) -> List[float]:
        try:
            result = genai.embed_content(
                model=self.embedding_model,
                content=text,
                task_type="retrieval_document",
            )
            return result["embedding"]
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise

    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            embedding = await self.generate_embedding(text)
            embeddings.append(embedding)
        return embeddings


gemini_service = GeminiService()
