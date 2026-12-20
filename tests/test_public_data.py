"""Regression checks for the public example and the boundary around local inputs."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from subtitle_sync.__main__ import DEMO, check_output, load

DISPLAY = "la batería está al 50% el viaje dura 12 minutos llegaremos a tiempo".split()
SPOKEN = (
    "la batería está al cincuenta por ciento el viaje dura doce minutos llegaremos a tiempo"
).split()


class PublicDataTests(unittest.TestCase):
    def test_only_demo_words_and_timestamps_are_in_the_exports(self):
        recognition = load(DEMO / "recognition.json")
        self.assertEqual(set(recognition), {"words"})
        self.assertEqual([w["text"] for w in recognition["words"]], DISPLAY)
        for word in recognition["words"]:
            self.assertEqual(set(word), {"text", "start", "end"})
        alignment = load(DEMO / "alignment.json")
        entries = alignment["tiers"]["words"]["entries"]
        self.assertEqual(alignment, {"tiers": {"words": {"entries": entries}}})
        self.assertEqual([text for begin, end, text in entries], SPOKEN)
        timings = json.loads((DEMO / "timings.json").read_text(encoding="utf-8"))
        self.assertEqual([item["text"] for item in timings], DISPLAY)
        self.assertEqual([token for item in timings for token in item["tokens"]], SPOKEN)

    def test_wave_has_only_a_pcm_header_and_the_sample_data(self):
        data = (DEMO / "speech.wav").read_bytes()
        self.assertEqual(data[:4], b"RIFF")
        self.assertEqual(data[8:16], b"WAVEfmt ")
        self.assertEqual(data[16:22], bytes([16, 0, 0, 0, 1, 0]))
        self.assertEqual(data[36:40], b"data")
        self.assertEqual(int.from_bytes(data[40:44], "little"), len(data) - 44)
        self.assertEqual(len(data), 226684)

    def test_numeric_measurements_contain_no_transcript(self):
        with (DEMO / "word-errors.csv").open(newline="", encoding="utf-8") as file:
            header, *rows = csv.reader(file)
        self.assertEqual(header, ["word", "scribe_ms", "mfa_ms"])
        self.assertEqual([row[0] for row in rows], list(map(str, range(1, 22))))
        for row in rows:
            self.assertEqual(len(row), 3)
            self.assertTrue(all(part.isascii() and part.isdecimal() for part in row))

    def test_cli_will_not_write_inside_the_website(self):
        for folder in (DEMO.parent, DEMO, DEMO / "local"):
            with self.subTest(folder=folder), self.assertRaises(ValueError):
                check_output(folder, [])

    def test_cli_preserves_input_exports_and_linked_files(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source = folder / "recognition.json"
            source.write_text("original")
            check_output(folder, [source])
            with self.assertRaises(ValueError):
                check_output(folder, [source], live=True)
            link = folder / "timings.json"
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                check_output(folder, [])
            link.unlink()
            link.hardlink_to(source)
            with self.assertRaises(ValueError):
                check_output(folder, [])
