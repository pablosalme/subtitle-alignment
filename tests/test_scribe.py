"""Exercise the actual SDK serializer and decoder, with no external requests or secrets."""

import io
import unittest
from email.parser import BytesParser
from email.policy import default
from importlib.util import find_spec
from unittest.mock import Mock

from subtitle_sync.__main__ import DEMO, load
from subtitle_sync.alignment import reconcile
from subtitle_sync.scribe import transcribe_scribe
from subtitle_sync.words import Word, read_mfa


class AdapterTests(unittest.TestCase):
    def test_require_one_synchronous_transcript(self):
        for result in (None, [], {"transcripts": []}):
            client = Mock()
            client.speech_to_text.convert.return_value = result
            with self.assertRaisesRegex(ValueError, "single-channel"):
                transcribe_scribe(client, io.BytesIO())


def example_response():
    """Handwritten fixture for the first sentence. These are NOT measured Scribe timings."""
    words = []
    for kind, text, start, end in [
        ("word", "La", 0.4, 0.58),
        ("spacing", " ", 0.58, 0.58),
        ("word", "batería", 0.58, 0.92),
        ("spacing", " ", 0.92, 0.92),
        ("word", "está", 0.92, 1.1),
        ("spacing", " ", 1.1, 1.1),
        ("word", "al", 1.1, 1.2),
        ("spacing", " ", 1.2, 1.2),
        ("word", "50", 1.2, 1.72),
        ("word", "%", 1.72, 2.3),
        ("audio_event", "(music)", 2.3, 2.6),
    ]:
        words.append(
            dict(type=kind, text=text, start=start, end=end, speaker_id="speaker_0", logprob=-0.1)
        )
    return {
        "language_code": "es",
        "language_probability": 0.99,
        "text": "La batería está al 50%(music)",
        "words": words,
        "transcription_id": "simulated",
    }


@unittest.skipUnless(find_spec("elevenlabs"), "Install the scribe extra to test the SDK")
class ScribeContractTests(unittest.TestCase):
    def convert(self, response):
        import httpx
        from elevenlabs.client import ElevenLabs

        audio = (DEMO / "speech.wav").read_bytes()
        calls = []

        def intercept(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/v1/speech-to-text")
            content_type = request.headers["content-type"]
            message = BytesParser(policy=default).parsebytes(
                f"Content-Type: {content_type}\r\n\r\n".encode() + request.read()
            )
            fields = {
                part.get_param("name", header="content-disposition"): part.get_payload(
                    decode=True
                )
                for part in message.iter_parts()
            }
            self.assertEqual(fields["model_id"], b"scribe_v2")
            self.assertEqual(fields["language_code"], b"es")
            self.assertEqual(fields["timestamps_granularity"], b"word")
            self.assertEqual(fields["tag_audio_events"].lower(), b"true")
            self.assertEqual(fields["diarize"].lower(), b"false")
            self.assertTrue(fields["file"] == audio)
            calls.append(request.method)
            return httpx.Response(200, json=response)

        with httpx.Client(transport=httpx.MockTransport(intercept), trust_env=False) as http:
            client = ElevenLabs(api_key="offline", httpx_client=http)
            result = transcribe_scribe(client, io.BytesIO(audio))
        self.assertEqual(calls, ["POST"])
        return result

    def test_sdk_to_alignment_with_split_percent_sign(self):
        words = self.convert(example_response())
        self.assertEqual([w.text for w in words], ["La", "batería", "está", "al", "50%"])
        self.assertEqual(words[-1], Word("50%", 1200, 2300))
        first_sentence = read_mfa(load(DEMO / "alignment.json"))[:7]
        matches = reconcile(words, first_sentence)
        self.assertEqual(matches[-1].tokens, ("cincuenta", "por", "ciento"))
        self.assertEqual(matches[-1].chosen, Word("50%", 1240, 2380))
        self.assertTrue(all(m.reason is None for m in matches))

    def test_absent_word_time_is_not_silently_filled_in(self):
        response = example_response()
        response["words"][0]["start"] = None
        with self.assertRaisesRegex(ValueError, "Timestamps"):
            self.convert(response)

    def test_overlapping_intervals_are_rejected(self):
        response = example_response()
        response["words"][2]["start"] = 0.1
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.convert(response)
