"""WER, CER, MER, WIL metrics via jiwer."""

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TranscriptMetrics:
    wer: Optional[float] = None
    cer: Optional[float] = None
    mer: Optional[float] = None
    wil: Optional[float] = None


def compute_metrics(reference: str, hypothesis: str) -> TranscriptMetrics:
    """Compute WER, CER, MER, WIL between reference and hypothesis text."""
    if not reference or not hypothesis:
        logger.warning("Cannot compute metrics: empty reference or hypothesis")
        return TranscriptMetrics()

    try:
        import jiwer

        # Word-level metrics
        word_output = jiwer.process_words(reference, hypothesis)
        wer = round(word_output.wer, 4)
        mer = round(word_output.mer, 4)
        wil = round(word_output.wil, 4)

        # Character-level error rate
        char_output = jiwer.process_characters(reference, hypothesis)
        cer = round(char_output.cer, 4)

        logger.info(
            f"Metrics — WER={wer:.4f}, CER={cer:.4f}, MER={mer:.4f}, WIL={wil:.4f}"
        )
        return TranscriptMetrics(wer=wer, cer=cer, mer=mer, wil=wil)

    except Exception as e:
        logger.error(f"Error computing metrics: {e}")
        return TranscriptMetrics()
