"""Recompute the original editor's paired word-onset errors, in milliseconds."""

import csv
from pathlib import Path
from statistics import mean, median


def evaluate(path: Path) -> dict:
    """These are absolute errors against the same reference, not signed timestamps."""
    pairs = {}
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file, strict=True)
        if next(rows, []) != ["word", "scribe_ms", "mfa_ms"]:
            raise ValueError("Expected word,scribe_ms,mfa_ms")
        for row in rows:
            try:
                word, before, after = map(int, row)
            except ValueError as exc:
                raise ValueError(f"Expected three integers at row {rows.line_num}") from exc
            if word < 1 or word in pairs or min(before, after) < 0:
                raise ValueError(f"Bad ID or negative error at row {rows.line_num}")
            pairs[word] = (before, after)
    if not pairs:
        raise ValueError("No paired errors to evaluate")
    before, after = zip(*pairs.values(), strict=True)
    return {
        "words": len(pairs),
        "scribe": {"mae_ms": round(mean(before), 2), "median_ms": median(before)},
        "mfa": {"mae_ms": round(mean(after), 2), "median_ms": median(after)},
        "improved": [i for i, (a, b) in pairs.items() if b < a],
        "unchanged": [i for i, (a, b) in pairs.items() if b == a],
        "worsened": [i for i, (a, b) in pairs.items() if b > a],
    }
