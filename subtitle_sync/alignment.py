"""Reconcile display words and acoustic tokens without silently shifting their order."""

from dataclasses import dataclass

from .spanish import spoken_tokens
from .words import Word, ordered


@dataclass(frozen=True)
class Match:
    original: Word
    chosen: Word
    tokens: tuple[str, ...]
    reason: str | None = None

    def record(self) -> dict:
        return {
            "text": self.original.text,
            "tokens": list(self.tokens),
            "asr_ms": [self.original.start, self.original.end],
            "subtitle_ms": [self.chosen.start, self.chosen.end],
            "source": "asr" if self.reason else "mfa",
            "fallback_reason": self.reason,
        }


def phrases(words: list[Word]) -> list[list[Word]]:
    """Use pauses over 350 ms or a 14-second budget as in the original editor."""
    result: list[list[Word]] = []
    for word in ordered(words):
        if (
            not result
            or word.start - result[-1][-1].end > 350
            or word.end - result[-1][0].start > 14_000
        ):
            result.append([])
        result[-1].append(word)
    return result


def windows(words: list[Word], duration: int):
    """Split gaps at their midpoints. Each sample belongs to only one window."""
    if not words or words[-1].end > duration:
        raise ValueError("Check the transcript against the audio duration")
    groups = phrases(words)
    left = 0
    for i, group in enumerate(groups):
        right = duration
        if i + 1 < len(groups):
            right = (group[-1].end + groups[i + 1][0].start) // 2
        yield left, right, group
        left = right


def reconcile(words: list[Word], alignment: list[Word]) -> list[Match]:
    """Only retime a phrase when the complete spoken sequence matches.

    Matching on count alone can assign a time to the wrong word. A single missing,
    extra or unknown token keeps the entire phrase on its original ASR clock.
    Other phrases are independent.
    """
    if not words:
        raise ValueError("The transcript is empty")
    ordered(alignment)
    end = max(words[-1].end, alignment[-1].end if alignment else 0)
    result = []
    cursor = 0
    for left, right, group in windows(words, end):
        start = cursor
        while cursor < len(alignment) and alignment[cursor].start < right:
            cursor += 1
        found = alignment[start:cursor]
        expanded = [spoken_tokens(w.text) for w in group]
        expected = [t for tokens in expanded for t in tokens]
        reason = None
        if any(not tokens for tokens in expanded):
            reason = "unrecognised_text"
        elif not found:
            reason = "missing_alignment"
        elif found[0].start < left or found[-1].end > right:
            reason = "crosses_boundary"
        elif [w.text for w in found] != expected:
            reason = "token_mismatch"

        index = 0
        for word, tokens in zip(group, expanded, strict=True):
            if reason:
                result.append(Match(word, word, tokens, reason))
            else:
                last = index + len(tokens) - 1
                chosen = Word(word.text, found[index].start, found[last].end)
                result.append(Match(word, chosen, tokens))
                index = last + 1
    ordered([m.chosen for m in result])
    return result
