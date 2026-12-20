"""Generate a fresh Spanish test clip locally using Piper and FFmpeg."""

import argparse
import io
import subprocess
import wave
from pathlib import Path

from piper_tts import PiperVoice

LINES = [
    "La batería está al cincuenta por ciento.",
    "El viaje dura doce minutos.",
    "Llegaremos a tiempo.",
]


def speech(voice: PiperVoice, sentence: str) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as stream:
        voice.synthesize_wav(sentence, stream)
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        "pipe:0",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "s16le",
        "pipe:1",
    ]
    result = subprocess.run(command, input=buffer.getvalue(), check=True, capture_output=True)
    return result.stdout


def silence(ms: int) -> bytes:
    return bytes(ms * 16 * 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("voice", type=Path, help="Local Spanish Piper .onnx and adjacent .json")
    parser.add_argument("output", type=Path, help="New WAV file to create")
    args = parser.parse_args()
    site = Path(__file__).resolve().parents[1] / "docs"
    if args.output.resolve().is_relative_to(site) or args.output.is_symlink():
        parser.error("Choose a regular file outside the public docs directory")
    if args.output.exists():
        parser.error("Choose a new file to keep the reference recording unchanged")
    voice = PiperVoice.load(args.voice)
    spoken = silence(375).join(speech(voice, line) for line in LINES)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with wave.open(str(args.output), "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        stream.writeframes(silence(210) + spoken + silence(155))


if __name__ == "__main__":
    main()
