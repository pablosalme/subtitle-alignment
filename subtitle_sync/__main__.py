"""Command line entry point for replay, local inference and paired-error analysis."""

import argparse
import csv
import json
import subprocess
import wave
from pathlib import Path

from .alignment import reconcile
from .captions import render
from .evaluation import evaluate
from .local import force_align, transcribe
from .words import read_asr, read_mfa

DEMO = Path(__file__).resolve().parents[1] / "docs" / "demo"


def load(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def dump(path: Path, data: object) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")


def export(asr: dict, mfa: dict, output: Path) -> None:
    matches = reconcile(read_asr(asr), read_mfa(mfa))
    words = [match.chosen for match in matches]
    output.mkdir(parents=True, exist_ok=True)
    dump(output / "timings.json", [match.record() for match in matches])
    for ext in ("srt", "vtt"):
        (output / f"subtitles.{ext}").write_text(
            render(words, vtt=ext == "vtt"), encoding="utf-8"
        )
    n = sum(match.reason is None for match in matches)
    print(f"{n}/{len(words)} words aligned. {len(words) - n} kept their ASR times.")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="action", required=True)
    demo = commands.add_parser("demo", help="Replay the synthetic example offline")
    demo.add_argument("--out", type=Path, default=Path("build/demo"))
    evaluation = commands.add_parser("evaluate", help="Summarise paired word-onset errors")
    evaluation.add_argument("csv", type=Path, nargs="?", default=DEMO / "word-errors.csv")
    saved = commands.add_parser("align", help="Reconcile an ASR export with an MFA word tier")
    saved.add_argument("--asr", type=Path, required=True)
    saved.add_argument("--mfa", type=Path, required=True)
    saved.add_argument("--out", type=Path, required=True)
    live = commands.add_parser("run", help="Run local models on a 16 kHz mono PCM WAV")
    live.add_argument("audio", type=Path)
    source = live.add_mutually_exclusive_group(required=True)
    source.add_argument("--model", type=Path, help="Local faster-whisper model directory")
    source.add_argument("--asr", type=Path, help="Existing word-level ASR export")
    live.add_argument("--dictionary", type=Path, required=True)
    live.add_argument("--acoustic", type=Path, required=True)
    live.add_argument("--out", type=Path, required=True)
    return root


def check_output(output: Path, inputs: list[Path], *, live: bool = False) -> None:
    """Keep local runs outside the site and preserve the original inputs."""
    site = DEMO.parent.resolve()
    folder = output.resolve()
    if folder.is_relative_to(site):
        raise ValueError("Choose an output directory outside the public docs directory")
    sources = {path.resolve() for path in inputs}
    names = ["timings.json", "subtitles.srt", "subtitles.vtt"]
    if live:
        names += ["recognition.json", "alignment.json"]
    for name in names:
        target = folder / name
        if (
            target.is_symlink()
            or target in sources
            or (target.exists() and target.stat().st_nlink > 1)
        ):
            raise ValueError("Refusing to overwrite an input file or a linked file")


def main() -> None:
    cli = parser()
    args = cli.parse_args()
    try:
        if args.action == "evaluate":
            print(json.dumps(evaluate(args.csv), indent=2))
            return
        inputs = [p for key, p in vars(args).items() if key != "out" and isinstance(p, Path)]
        check_output(args.out, inputs, live=args.action == "run")
        if args.action == "demo":
            export(load(DEMO / "recognition.json"), load(DEMO / "alignment.json"), args.out)
        elif args.action == "align":
            export(load(args.asr), load(args.mfa), args.out)
        else:
            asr = load(args.asr) if args.asr else transcribe(args.audio, args.model)
            words = read_asr(asr)
            mfa = force_align(args.audio, words, args.dictionary, args.acoustic)
            export(asr, mfa, args.out)
            # Never copy a provider's raw response, IDs or other metadata.
            minimal = {
                "words": [
                    {"text": w.text, "start": w.start / 1000, "end": w.end / 1000} for w in words
                ]
            }
            dump(args.out / "recognition.json", minimal)
            dump(args.out / "alignment.json", mfa)
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        csv.Error,
        wave.Error,
        EOFError,
        RuntimeError,
        subprocess.TimeoutExpired,
    ) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
