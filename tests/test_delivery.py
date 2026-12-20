import csv
import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from subtitle_sync.__main__ import DEMO, export, load
from subtitle_sync.captions import cues, render, stamp, wrap
from subtitle_sync.evaluation import evaluate
from subtitle_sync.words import Word


class CaptionTests(unittest.TestCase):
    def test_srt_and_vtt(self):
        words = [Word("uno", 0, 100), Word("dos", 500, 1010)]
        self.assertIn("2\n00:00:00,500 --> 00:00:01,010\ndos", render(words, vtt=False))
        self.assertTrue(render(words, vtt=True).startswith("WEBVTT\n\n00:00:00.000 --> "))
        self.assertEqual(stamp(3_602_003, False), "01:00:02,003")

    def test_balanced_lines(self):
        group = [
            Word(s, i * 300, (i + 1) * 300) for i, s in enumerate("vamos a la ciudad hoy".split())
        ]
        self.assertEqual(wrap(group, width=16), "vamos\na la ciudad hoy")
        self.assertEqual(wrap(group, width=4), None)

    def test_short_caption_breaks_do_not_lose_words(self):
        words = [Word("tiempo", 250 * i, 250 * (i + 1)) for i in range(50)]
        lines = cues(words)
        self.assertTrue(all(b - a <= 5000 for a, b, _ in lines))
        self.assertTrue(all(len(line) <= 36 for _, _, t in lines for line in t.splitlines()))
        self.assertEqual(sum(len(t.split()) for _, _, t in lines), 50)

    def test_plain_text_only(self):
        self.assertIn("&lt;voz&gt; &amp;", render([Word("<voz> &", 0, 100)], vtt=True))


class BenchmarkTests(unittest.TestCase):
    def test_historical_totals(self):
        report = evaluate(DEMO / "word-errors.csv")
        self.assertEqual(report["words"], 21)
        self.assertEqual(report["scribe"], {"mae_ms": 43.19, "median_ms": 19})
        self.assertEqual(report["mfa"], {"mae_ms": 19.1, "median_ms": 17})
        self.assertEqual(
            [len(report[k]) for k in ("improved", "unchanged", "worsened")], [12, 2, 7]
        )
        self.assertIn(14, report["worsened"])

    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.csv"
            for rows in ("", "0,0,0", "1,-1,2", "1,0,0\n1,0,0", "1,0", "1,a,2", "1,2,3,4"):
                path.write_text("word,scribe_ms,mfa_ms\n" + rows)
                with self.subTest(rows=rows), self.assertRaises((ValueError, csv.Error)):
                    evaluate(path)
            path.write_text("bad,header\n1,2,3")
            with self.assertRaises(ValueError):
                evaluate(path)


class FullDemoTests(unittest.TestCase):
    def test_demo_matches_released_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-m", "subtitle_sync", "demo", "--out", tmp],
                cwd=DEMO.parents[1],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("13/13", result.stdout)
            for name in ("subtitles.srt", "subtitles.vtt", "timings.json"):
                self.assertEqual((Path(tmp) / name).read_text(), (DEMO / name).read_text())

    def test_demo_times_fit_the_waveform(self):
        with wave.open(str(DEMO / "speech.wav")) as audio:
            self.assertEqual(
                (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()), (16000, 1, 2)
            )
            duration = audio.getnframes() / audio.getframerate() * 1000
        data = json.loads((DEMO / "timings.json").read_text())
        self.assertEqual((len(data), sum(len(w["tokens"]) for w in data)), (13, 15))
        self.assertEqual(data[4]["text"], "50%")
        self.assertEqual(data[4]["subtitle_ms"], [1240, 2380])
        self.assertEqual(data[10]["text"], "llegaremos")
        self.assertEqual(data[10]["subtitle_ms"][0] - data[10]["asr_ms"][0], 1120)
        self.assertTrue(all(w["subtitle_ms"][1] <= duration for w in data))

    def test_only_selected_fields_reach_the_output(self):
        words = load(DEMO / "recognition.json")
        words["words"][0]["unrelated_metadata"] = "not-for-export"
        aligned = load(DEMO / "alignment.json")
        aligned["unrelated_metadata"] = "not-for-export"
        with tempfile.TemporaryDirectory() as tmp:
            export(words, aligned, Path(tmp))
            for path in Path(tmp).iterdir():
                self.assertNotIn("not-for-export", path.read_text())
