import unittest

from subtitle_sync.alignment import phrases, reconcile, windows
from subtitle_sync.spanish import cardinal, spoken_tokens
from subtitle_sync.words import Word, read_asr, read_mfa


class SpanishTests(unittest.TestCase):
    def test_numbers(self):
        for value, expected in {
            0: "cero",
            16: "dieciséis",
            45: "cuarenta y cinco",
            100: "cien",
            104: "ciento cuatro",
            2026: "dos mil veintiséis",
            21000: "veintiún mil",
            31001: "treinta y un mil uno",
        }.items():
            with self.subTest(value=value):
                self.assertEqual(cardinal(value), expected)

    def test_display_token_expansion(self):
        self.assertEqual(spoken_tokens("50%"), ("cincuenta", "por", "ciento"))
        self.assertEqual(spoken_tokens("T3"), ("t", "tres"))
        self.assertEqual(spoken_tokens("¡BATERI\u0301A!"), ("batería",))
        self.assertEqual(spoken_tokens("12,05"), ("doce", "coma", "cero", "cinco"))
        self.assertEqual(spoken_tokens("007"), ("cero", "cero", "siete"))
        self.assertEqual(
            spoken_tokens("-1.5%"), ("menos", "uno", "coma", "cinco", "por", "ciento")
        )

    def test_scribe_style_input(self):
        rows = [
            {"text": "hola", "type": "word", "start": 0.0, "end": 0.1},
            {"text": " ", "type": "spacing"},
            {"text": "(sound)", "type": "audio_event"},
            {"text": "50", "start": 0.2, "end": 0.5},
            {"text": "%", "start": 0.5, "end": 0.7},
            {"text": ".", "start": 0.7, "end": 0.7},
        ]
        self.assertEqual(
            read_asr({"words": rows}), [Word("hola", 0, 100), Word("50%.", 200, 700)]
        )

    def test_invalid_times(self):
        for start in [-1, float("inf"), float("nan"), True, "0.5", 1, 2]:
            with self.subTest(start=start), self.assertRaises(ValueError):
                read_asr({"words": [{"text": "voz", "start": start, "end": 1}]})

    def test_invalid_captions(self):
        for text in ["hola\nmundo", "a --> b", "!!", " "]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_asr({"words": [{"text": text, "start": 0, "end": 1}]})

    def test_mfa_silences(self):
        data = {
            "tiers": {
                "words": {"entries": [[0, 0.2, "<eps>"], [0.2, 0.4, "voz"], [0.4, 0.6, ""]]}
            }
        }
        self.assertEqual(read_mfa(data), [Word("voz", 200, 400)])


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.words = [Word("hola", 0, 100), Word("50%", 120, 800), Word("fin", 1600, 1810)]
        self.mfa = [
            Word("hola", 20, 140),
            Word("cincuenta", 150, 500),
            Word("por", 500, 600),
            Word("ciento", 602, 900),
            Word("fin", 1610, 1800),
        ]

    def test_expanded_numbers_keep_their_display_form(self):
        result = reconcile(self.words, self.mfa)
        self.assertEqual(result[1].chosen, Word("50%", 150, 900))
        self.assertEqual(result[1].tokens, ("cincuenta", "por", "ciento"))
        self.assertEqual(result[1].record()["asr_ms"], [120, 800])

    def test_missing_token_does_not_shift_the_next_phrase(self):
        result = reconcile(self.words, self.mfa[:2] + self.mfa[3:])
        self.assertEqual([r.chosen for r in result], self.words[:2] + [self.mfa[-1]])
        self.assertEqual(result[1].reason, "token_mismatch")
        self.assertIsNone(result[2].reason)

    def test_equal_counts_are_insufficient(self):
        for token in ("<unk>", "para", "spn"):
            changed = self.mfa.copy()
            changed[2] = Word(token, 500, 600)
            result = reconcile(self.words, changed)
            self.assertEqual(result[1].chosen, self.words[1])
            self.assertEqual(result[2].chosen, self.mfa[4])

    def test_empty_alignment_is_a_visible_fallback(self):
        result = reconcile(self.words, [])
        self.assertTrue(all(r.reason == "missing_alignment" for r in result))
        self.assertEqual([r.chosen for r in result], self.words)

    def test_extra_token_falls_back(self):
        result = reconcile(self.words, self.mfa + [Word("ruido", 1910, 2050)])
        self.assertEqual(result[-1].reason, "token_mismatch")
        self.assertIsNone(result[0].reason)

    def test_cross_boundary_falls_back(self):
        changed = self.mfa.copy()
        changed[3] = Word("ciento", 602, 1210)
        self.assertEqual(reconcile(self.words, changed)[1].reason, "crosses_boundary")

    def test_repeated_words_keep_sequence(self):
        words = [Word("sí", 0, 100), Word("sí", 120, 220)]
        aligned = [Word("sí", 10, 95), Word("sí", 130, 210)]
        self.assertEqual([m.chosen for m in reconcile(words, aligned)], aligned)

    def test_reject_overlap(self):
        with self.assertRaises(ValueError):
            reconcile(self.words, [Word("hola", 0, 90), Word("otra", 70, 200)])

    def test_pause_boundary(self):
        words = [Word("a", 0, 100), Word("b", 450, 500), Word("c", 851, 1100)]
        self.assertEqual([len(g) for g in phrases(words)], [2, 1])
        self.assertEqual([(a, b) for a, b, _ in windows(words, 1200)], [(0, 675), (675, 1200)])

    def test_long_utterance_has_a_cutoff(self):
        words = [Word("sí", i * 500, (i + 1) * 500) for i in range(29)]
        self.assertEqual([len(g) for g in phrases(words)], [28, 1])

    def test_reject_transcript_longer_than_audio(self):
        with self.assertRaises(ValueError):
            list(windows(self.words, 1000))
