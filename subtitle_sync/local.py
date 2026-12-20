"""Optional local inference. No provider SDK, authentication or upload is required."""

import json
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from .alignment import windows
from .spanish import spoken_tokens
from .words import Word, read_mfa


def transcribe(audio: Path, model: Path) -> dict:
    """Run an existing local CTranslate2 Whisper model, without fetching weights."""
    for name in ("config.json", "model.bin", "tokenizer.json"):
        if not (model / name).is_file():
            raise ValueError(f"Local Whisper directory needs {name}")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Install the optional asr dependencies first") from exc

    recogniser = WhisperModel(
        str(model.resolve()),
        device="cpu",
        compute_type="int8",
        local_files_only=True,
        cpu_threads=4,
    )
    segments, _ = recogniser.transcribe(
        str(audio),
        language="es",
        word_timestamps=True,
        temperature=0,
        beam_size=5,
        condition_on_previous_text=False,
    )
    return {
        "words": [
            {"text": w.word.strip(), "start": float(w.start), "end": float(w.end)}
            for segment in segments
            for w in segment.words
        ]
    }


def force_align(audio: Path, words: list[Word], dictionary: Path, acoustic: Path) -> dict:
    """Align short windows and translate each local timestamp back to the clip clock."""
    binary = shutil.which("mfa")
    if binary is None:
        raise RuntimeError("Install Montreal Forced Aligner and add mfa to PATH")
    if not dictionary.is_file() or not acoustic.is_file():
        raise ValueError("Provide local MFA dictionary and acoustic model files")

    entries = []
    with wave.open(str(audio), "rb") as wav, tempfile.TemporaryDirectory() as work:
        rate = wav.getframerate()
        if (rate, wav.getnchannels(), wav.getsampwidth()) != (16_000, 1, 2):
            raise ValueError("Expected 16 kHz, mono, 16-bit PCM WAV")
        root = Path(work)
        # Keep MFA's corpus, logs and intermediate files inside a disposable directory.
        env = {
            "PATH": os.environ["PATH"],
            "HOME": work,
            "MFA_ROOT_DIR": str(root / "mfa"),
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
        }
        duration = round(wav.getnframes() * 1_000 / rate)
        for i, (start, end, group) in enumerate(windows(words, duration)):
            clip = root / f"part{i}.wav"
            tokens = [token for item in group for token in spoken_tokens(item.text)]
            transcript = clip.with_suffix(".lab")
            transcript.write_text(" ".join(tokens) + "\n", encoding="utf-8")
            wav.setpos(start * 16)
            with wave.open(str(clip), "wb") as section:
                section.setparams(wav.getparams())
                section.writeframes(wav.readframes((end - start) * 16))
            output = clip.with_suffix(".json")
            command = [
                binary,
                "align_one",
                "--output_format",
                "json",
                "--clean",
                "--single_speaker",
                "-t",
                str(root / "tmp"),
                str(clip),
                str(transcript),
                str(dictionary.resolve()),
                str(acoustic.resolve()),
                str(output),
            ]
            run = subprocess.run(
                command, cwd=work, env=env, capture_output=True, timeout=180, check=False
            )
            if run.returncode or not output.is_file():
                raise RuntimeError(f"MFA could not align phrase {i + 1} (exit {run.returncode})")
            aligned = read_mfa(json.loads(output.read_text(encoding="utf-8")))
            for token in aligned:
                if token.end > end - start:
                    raise ValueError("MFA returned a time outside the audio window")
                entries.append(
                    [(token.start + start) / 1000, (token.end + start) / 1000, token.text]
                )
    return {"tiers": {"words": {"entries": entries}}}
