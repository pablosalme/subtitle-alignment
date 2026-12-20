"""Short, non-overlapping SRT and WebVTT cues with balanced Spanish line breaks."""

from html import escape

from .alignment import phrases
from .words import Word

WEAK_ENDINGS = {"a", "al", "de", "del", "el", "en", "la", "las", "los", "para", "por", "y"}


def wrap(words: list[Word], width: int = 36) -> str | None:
    """Prefer one line. For two lines, avoid leaving articles on the first line."""
    pieces = [word.text for word in words]
    text = " ".join(pieces)
    if len(text) <= width or len(pieces) == 1:
        return text
    candidates = []
    for index in range(1, len(pieces)):
        top, bottom = " ".join(pieces[:index]), " ".join(pieces[index:])
        if max(len(top), len(bottom)) <= width:
            penalty = width if pieces[index - 1].lower() in WEAK_ENDINGS else 0
            candidates.append((abs(len(top) - len(bottom)) + penalty, top, bottom))
    if not candidates:
        return None
    _, top, bottom = min(candidates)
    return top + "\n" + bottom


def cues(words: list[Word]) -> list[tuple[int, int, str]]:
    result = []
    for group in phrases(words):
        current = []
        for word in group:
            if current and (
                word.end - current[0].start > 5_000
                or current[-1].text.endswith((".", "!", "?"))
                or wrap([*current, word]) is None
            ):
                result.append((current[0].start, current[-1].end, wrap(current)))
                current = []
            current.append(word)
        result.append((current[0].start, current[-1].end, wrap(current)))
    return result


def stamp(ms: int, vtt: bool) -> str:
    minutes, rest = divmod(ms, 60_000)
    hours, minutes = divmod(minutes, 60)
    seconds, digits = divmod(rest, 1_000)
    separator = "." if vtt else ","
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{digits:03}"


def render(words: list[Word], *, vtt: bool) -> str:
    blocks = ["WEBVTT"] if vtt else []
    for number, (start, end, text) in enumerate(cues(words), start=1):
        prefix = "" if vtt else f"{number}\n"
        timing = f"{stamp(start, vtt)} --> {stamp(end, vtt)}"
        blocks.append(f"{prefix}{timing}\n{escape(text, quote=False)}")
    return "\n\n".join(blocks) + "\n"
