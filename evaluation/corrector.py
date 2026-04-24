"""Bitcoin-domain LLM correction pass using GPT-4o-mini.

Fixes transcription errors for Bitcoin-specific terminology that STT models
commonly mangle. Does not paraphrase or change meaning.
"""

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a Bitcoin transcript corrector. Fix transcription errors \
only — do not paraphrase or change meaning.
Common Bitcoin terms STT models mangle:
UTXO, Schnorr, Taproot, SegWit, mempool, timechain, zkSNARK,
Lightning Network, Hashrate, BIP-340, BIP-341, BIP-342, BIP-32,
multisig, timelocks, CheckLockTimeVerify, CheckSequenceVerify,
Miniscript, Descriptors, PSBT, Coinjoin, PayJoin, Silent Payments,
Stratum V2, Braidpool, ocean.xyz, Fedimint, Cashu, ecash,
Adam Back, Pieter Wuille, Andrew Poelstra, Greg Maxwell,
Andreas Antonopoulos, Nick Szabo, Hal Finney, Luke Dashjr.
Return ONLY the corrected transcript."""

MAX_CHUNK_CHARS = 12000
OVERLAP_CHARS = 200


def _split_into_chunks(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            split = text.rfind(". ", start, end)
            if split != -1:
                end = split + 1
        chunks.append(text[start:end].strip())
        start = end - OVERLAP_CHARS if end < len(text) else end
    return chunks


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
        logger.debug("(corrector) Using Azure OpenAI")
        return openai.AzureOpenAI(
            api_key=azure_key,
            azure_endpoint=azure_endpoint,
            api_version=api_version,
        ), os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None, None
    logger.debug("(corrector) Using OpenAI")
    return openai.OpenAI(api_key=api_key), "gpt-4o-mini"


def correct_transcript(raw_text: str) -> Optional[str]:
    """Run Bitcoin-domain correction on raw transcript text."""
    try:
        client, model = _get_client()
    except ImportError as e:
        logger.error(f"(corrector) openai package not available: {e}")
        return None

    if client is None:
        logger.warning("(corrector) No LLM credentials found — skipping correction")
        return None

    try:
        chunks = _split_into_chunks(raw_text)
        corrected_chunks = []

        for i, chunk in enumerate(chunks):
            logger.info(
                f"(corrector) Processing chunk {i + 1}/{len(chunks)} ({len(chunk)} chars)"
            )
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": chunk},
                ],
                temperature=0.0,
            )
            corrected_chunks.append(response.choices[0].message.content.strip())

        corrected = " ".join(corrected_chunks)
        logger.info(f"(corrector) Correction complete ({len(corrected)} chars)")
        return corrected

    except Exception as e:
        logger.error(f"(corrector) Error during correction: {e}")
        return None
