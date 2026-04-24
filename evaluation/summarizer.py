"""Structured summarization using GPT-4o-mini with JSON output."""

import json
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert Bitcoin content analyst. Given a transcript of a \
Bitcoin talk or conference presentation, produce a structured JSON summary.

Return ONLY valid JSON matching this exact schema:
{
  "speaker_identified": "<speaker name or null>",
  "core_argument": "<2-3 sentence summary of the main thesis>",
  "key_points": ["<point 1>", "<point 2>", "<point 3>", "<point 4>", "<point 5>"],
  "bitcoin_concepts": ["<concept 1>", "<concept 2>"],
  "target_audience": "<beginner|intermediate|advanced>"
}

Guidelines:
- key_points: maximum 5 bullets, each one concise sentence
- bitcoin_concepts: list all Bitcoin-specific technical terms referenced
- target_audience: beginner = no technical knowledge assumed, intermediate = Bitcoin basics known, advanced = developer/researcher level
- speaker_identified: infer from context if possible, else null"""


def _get_client():
    """Return an OpenAI-compatible client.

    Prefers Azure OpenAI when AZURE_OPENAI_API_KEY + AZURE_OPENAI_ENDPOINT are set,
    falls back to plain OpenAI via OPENAI_API_KEY.
    """
    import openai

    azure_key = os.getenv("AZURE_OPENAI_API_KEY")
    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    if azure_key and azure_endpoint:
        api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        logger.debug("(summarizer) Using Azure OpenAI")
        return openai.AzureOpenAI(
            api_key=azure_key,
            azure_endpoint=azure_endpoint,
            api_version=api_version,
        ), os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None, None
    logger.debug("(summarizer) Using OpenAI")
    return openai.OpenAI(api_key=api_key), "gpt-4o-mini"


def summarize_transcript(
    text: str,
    video_id: str,
    provider: str = "gpt-4o-mini",
) -> Optional[dict]:
    """Generate structured summary of transcript text."""
    try:
        client, model = _get_client()
    except ImportError as e:
        logger.error(f"(summarizer) openai package not available: {e}")
        return None

    if client is None:
        logger.warning("(summarizer) No LLM credentials found — skipping summarization")
        return None

    truncated = text[:16000] if len(text) > 16000 else text

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Transcript:\n\n{truncated}"},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )

        raw_json = response.choices[0].message.content.strip()
        parsed = json.loads(raw_json)
        logger.info(f"(summarizer) Summary generated for {video_id}")
        return parsed

    except json.JSONDecodeError as e:
        logger.error(f"(summarizer) JSON parse error: {e}")
        return None
    except Exception as e:
        logger.error(f"(summarizer) Error during summarization: {e}")
        return None
