"""Optional adapter for a single-speaker Spanish recording, using the ElevenLabs SDK."""

from typing import TYPE_CHECKING, BinaryIO

from .words import Word, read_asr

if TYPE_CHECKING:
    from elevenlabs.client import ElevenLabs


def transcribe_scribe(client: "ElevenLabs", audio: BinaryIO) -> list[Word]:
    """A real client sends audio to ElevenLabs. The example uses an in-memory transport."""
    result = client.speech_to_text.convert(
        file=audio,
        model_id="scribe_v2",
        language_code="es",
        timestamps_granularity="word",
        tag_audio_events=True,
        diarize=False,
    )
    rows = getattr(result, "words", None)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a single-channel Scribe transcript with word timestamps")
    # Keep only timing inputs. The rest of the response can include request or speaker IDs.
    words = [{"text": w.text, "start": w.start, "end": w.end, "type": w.type} for w in rows]
    return read_asr({"words": words})
