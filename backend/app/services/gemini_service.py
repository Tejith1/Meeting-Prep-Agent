import google.generativeai as genai
from typing import List, Optional, Dict, Any
from app.core.config import settings
from app.schemas.schemas import StructuredSummary, SummaryTopic
import json
import logging

logger = logging.getLogger(__name__)

genai.configure(api_key=settings.GEMINI_API_KEY)


class GeminiService:
    def __init__(self):
        self.model = genai.GenerativeModel(settings.GEMINI_MODEL)
        self.embedding_model = settings.GEMINI_EMBEDDING_MODEL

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
            response = await self.model.generate_content_async(
                prompt,
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                )
            )

            result = json.loads(response.text)
            return StructuredSummary(**result)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini JSON response: {e}")
            logger.error(f"Response text: {response.text}")
            raise ValueError("AI returned invalid JSON")
        except Exception as e:
            logger.error(f"Gemini summarization failed: {e}")
            raise

    async def generate_embedding(self, text: str) -> List[float]:
        try:
            result = genai.embed_content(
                model=self.embedding_model,
                content=text,
                task_type="retrieval_document"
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