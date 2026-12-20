"""Small adapters for ASR word timestamps and MFA word tiers, in integer milliseconds."""

import math
import unicodedata
from dataclasses import dataclass

from .spanish import spoken_tokens


@dataclass(frozen=True)
class Word:
    text: str
    start: int
    end: int

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("A word needs nonempty text")
        if any(ord(c) < 32 for c in self.text) or "-->" in self.text:
            raise ValueError("Invalid control character or caption delimiter in a word")
        if self.start < 0 or self.end <= self.start:
            raise ValueError("Word intervals must be positive and start at or after zero")


def milliseconds(seconds: float) -> int:
    if isinstance(seconds, bool) or not isinstance(seconds, float | int):
        raise ValueError("Timestamps must be numbers in seconds")
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid timestamp")
    return round(seconds * 1000)


def ordered(words: list[Word]) -> list[Word]:
    if any(a.end > b.start for a, b in zip(words, words[1:], strict=False)):
        raise ValueError("Overlapping or out-of-order word times")
    return words


def read_asr(payload: dict) -> list[Word]:
    """Accept Scribe-style word exports or the local Whisper adapter."""
    rows = payload.get("words")
    if not isinstance(rows, list):
        raise ValueError("Expected an ASR words list")
    result = []
    for row in rows:
        kind = row.get("type", "word")
        if kind in {"spacing", "audio_event"}:
            continue
        if kind != "word":
            raise ValueError("Unsupported ASR record type")
        text = row["text"].strip()
        if not text:
            continue
        start, end = milliseconds(row["start"]), milliseconds(row["end"])
        # Some recognisers split a percent sign from the number it belongs to.
        if result and (text == "%" or all(ch in ".,!?;:" for ch in text)):
            prev = result.pop()
            if start < prev.start or end < start:
                raise ValueError("Invalid punctuation timestamp")
            result.append(Word(prev.text + text, prev.start, max(prev.end, end)))
        else:
            if not spoken_tokens(text):
                raise ValueError("Cannot derive spoken Spanish tokens for this word")
            result.append(Word(text, start, end))
    if not result:
        raise ValueError("ASR export contains no spoken words")
    return ordered(result)


def read_mfa(payload: dict) -> list[Word]:
    """Discard silence intervals but keep unknown labels as evidence of a mismatch."""
    rows = payload["tiers"]["words"]["entries"]
    result = []
    for start, end, label in rows:
        token = unicodedata.normalize("NFC", label.strip().lower())
        if token not in {"", "<eps>", "sil", "<sil>"}:
            result.append(Word(token, milliseconds(start), milliseconds(end)))
    return ordered(result)
