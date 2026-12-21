# Speech recognition and subtitle alignment

**[Try the audio demo](https://pablosalme.github.io/subtitle-alignment/?lang=en)** · [Leer en español](README.es.md) · [ElevenLabs Scribe](#elevenlabs-scribe) · [Python implementation](subtitle_sync/alignment.py) · [Local model setup](MODELS.md)

A transcript can be correct while the subtitle appears during a pause. In this seven-second Spanish example, Whisper places *llegaremos* at **4.48 s**. Montreal Forced Aligner (MFA) places it at **5.60 s**. Select the word in the player, replay the excerpt and switch between the two timings.

The player highlights the same text over the same audio. The 1.12 s difference tells us how much the word moved. Assessing accuracy requires a separate reference.

## Reproduce the subtitles in under a minute

From a checkout with Python 3.10 or later, run the following in the repository root. The replay uses the standard library and saved model outputs. It needs no account, downloads or API keys.

```sh
git clone https://github.com/pablosalme/subtitle-alignment.git
cd subtitle-alignment
python3 -m subtitle_sync demo
python3 -m unittest discover -s tests -q
```

The replay matches 13 displayed words to 15 spoken tokens and writes three cues to `build/demo/`. Inspect the released [SRT](docs/demo/subtitles.srt), [WebVTT](docs/demo/subtitles.vtt) and [word-by-word decisions](docs/demo/timings.json). To transcribe the [WAV](docs/demo/speech.wav) again and run MFA on a CPU, follow the [model instructions](MODELS.md).

## ElevenLabs Scribe

My editor transcribed recorded speech with Scribe v2. The public [Python adapter](subtitle_sync/scribe.py) uses the [ElevenLabs SDK](https://elevenlabs.io/docs/api-reference/speech-to-text/convert) to request Spanish word timestamps. It keeps only the words and their intervals. The browser demo above uses Whisper.

The [offline integration test](tests/test_scribe.py) exercises the real SDK with an in-memory HTTP transport. It inspects the multipart request, returns a handwritten response for the first sentence and aligns a split `50` and `%` with three spoken tokens. Missing times or overlapping words fail the check. The mock timestamps are test inputs, not accuracy measurements.

After installing the optional dependencies, this test uses no account, network or credits.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[scribe]"
.venv/bin/python -m unittest discover -s tests -p test_scribe.py -v
```

Only the test supplies a mock client. Calling the adapter with a live client sends the supplied audio to ElevenLabs and may incur charges. The player and the default CLI do not call this adapter.

## The engineering problem

A subtitle displays **50%**. The aligner hears **cincuenta por ciento**. Assigning one timestamp per written word would move every following word out of place.

1. [Read the transcript](subtitle_sync/words.py). Take word intervals in seconds from a saved ASR export or [run faster-whisper locally](subtitle_sync/local.py). Validate the order and convert times to integer milliseconds.
2. [Expand the spoken forms](subtitle_sync/spanish.py). Keep the original text for display. In this clip the three spoken tokens for `50%` span 1.24–2.38 s.
3. [Align and check](subtitle_sync/alignment.py). Split at pauses longer than 350 ms or a 14 s phrase limit. Translate local times back to the clip timeline. Accept a phrase only when the sequence of spoken tokens matches in full.
4. [Render captions](subtitle_sync/captions.py). Rebuild display words, split around pauses and balance the lines. Each word records both timing intervals, the source chosen and any fallback reason.

If the aligner replaces *por* with an unknown token, the number of tokens still looks right. The [regression tests](tests/test_alignment.py) show why the whole affected phrase keeps the ASR times, while the next phrase can still use MFA. Invalid intervals and failed model runs stop the command.

## What changed in the original editor?

I designed a [video editing workflow](https://github.com/pablosalme/portfolio-pabsalme/blob/efb76ca6b91d39830708d0d1e17f17fd2bff292e/src/content/proyectos/en/editor-video.md) for OBS recordings and directed its implementation with Claude Code. The original used ElevenLabs Scribe for speech recognition. This standalone adaptation uses synthetic speech, local Whisper inference and stricter token matching. I used AI coding assistance to prepare the public version.

In a **separate recording of 21 words**, the original experiment compared two word start times against the same automatic acoustic reference. Recompute the summaries from the [paired absolute errors](docs/demo/word-errors.csv) with `python3 -m subtitle_sync evaluate`.

| Word onset error | Scribe | After MFA |
| --- | ---: | ---: |
| Mean absolute error | 43.19 ms | 19.10 ms |
| Median absolute error | 19 ms | 17 ms |
| Word 7 | 147 ms | 3 ms |
| Word 14 | 5 ms | 35 ms |

**12 improved, 2 stayed the same and 7 got worse.** A few large shifts explain much of the change in the mean. This one clip cannot establish a general accuracy gain or compare Scribe with Whisper. The [published measurements](https://github.com/pablosalme/portfolio-pabsalme/blob/efb76ca6b91d39830708d0d1e17f17fd2bff292e/src/components/casos/tiempos.ts) allow independent checking of the arithmetic. Reproducing the reference itself would require the original, private recording.

## Scope and privacy

The demo uses a [short script](tools/synthesise.py) voiced locally with [Piper](https://github.com/OHF-Voice/piper1-gpl) and the [Spanish davefx voice](https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/es/es_ES/davefx/medium/MODEL_CARD). Only the synthetic example and the numeric error pairs ship with the code. Model weights, original recordings, transcripts and editor history stay out of the repository.

This example targets single-speaker Spanish speech. The normalizer covers common numbers and percentages. Dates, abbreviations, multiple speakers and background noise need separate validation. Local outputs include the words you transcribe. Keep them outside `docs/` and review any data before sharing it.
