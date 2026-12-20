# Running the models locally · Ejecución local

[English overview](README.md) · [Resumen en español](README.es.md)

The [player](https://pablosalme.github.io/subtitle-alignment/?lang=en) and `python3 -m subtitle_sync demo` use saved predictions. The optional steps below regenerate those predictions on a CPU. Only the setup and downloads require Internet access.

El [reproductor](https://pablosalme.github.io/subtitle-alignment/) y `python3 -m subtitle_sync demo` usan predicciones guardadas. Los pasos opcionales siguientes vuelven a generarlas en CPU. Solo se necesita conexión para la instalación y las descargas.

## 1. Environment · Entorno

Run from the root of a fresh checkout. Tested with Python 3.11, [micromamba](https://mamba.readthedocs.io/en/latest/installation/micromamba-installation.html) and curl on Apple silicon. Keep [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [Montreal Forced Aligner](https://montreal-forced-aligner.readthedocs.io/en/latest/user_guide/workflows/alignment.html) in separate environments to isolate their dependencies.

Ejecuta estos comandos desde la raíz de una copia nueva. Se probaron con Python 3.11, micromamba y curl en un Mac con chip de Apple. Cada modelo usa un entorno independiente. En la misma sesión de terminal, conserva la ruta de MFA en `PATH` y ejecuta el programa con `.venv/bin/python`.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -e ".[asr]" "ctranslate2==4.9.4"
micromamba create -y -p "$PWD/.mfa-env" -c conda-forge python=3.11 montreal-forced-aligner=3.4.4
export PATH="$PWD/.mfa-env/bin:$PATH"
```

## 2. Public model files · Modelos públicos

[Whisper Base](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) · [Spanish dictionary](https://github.com/MontrealCorpusTools/mfa-models/releases/tag/dictionary-spanish_spain_mfa-v3.3.0) · [Spanish acoustic model](https://github.com/MontrealCorpusTools/mfa-models/releases/tag/acoustic-spanish_mfa-v3.3.0)

```sh
mkdir -p models/whisper
asr='https://huggingface.co/Systran/faster-whisper-base/resolve/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66'
for file in config.json model.bin tokenizer.json vocabulary.txt; do
  curl -q -fsSL "$asr/$file" -o "models/whisper/$file" || break
done
mfa='https://github.com/MontrealCorpusTools/mfa-models/releases/download'
curl -q -fsSL "$mfa/dictionary-spanish_spain_mfa-v3.3.0/spanish_spain_mfa.dict" -o models/spanish_spain_mfa.dict
curl -q -fsSL "$mfa/acoustic-spanish_mfa-v3.3.0/spanish_mfa.zip" -o models/spanish_mfa.zip
```

## 3. Inference · Transcripción y alineación

Use the bundled 16 kHz, 16-bit, single-channel PCM WAV. For a different recording, supply a file with the same format. For an existing word-level transcript, replace `--model models/whisper` with `--asr docs/demo/recognition.json` or the path to your export in that format.

Usa el WAV incluido o una grabación propia en PCM de 16 kHz, 16 bits y un canal. Si ya tienes una transcripción con intervalos por palabra, sustituye `--model models/whisper` por `--asr docs/demo/recognition.json` o la ruta a tu archivo con ese formato.

```sh
.venv/bin/python -m subtitle_sync run docs/demo/speech.wav \
  --model models/whisper \
  --dictionary models/spanish_spain_mfa.dict \
  --acoustic models/spanish_mfa.zip \
  --out build/live
```

Inspect `build/live/recognition.json`, `alignment.json`, `timings.json`, `subtitles.srt` and `subtitles.vtt`. Results may vary across CPUs or library versions. Compare against the fixed outputs with the following command.

En `build/live/` se guardan las palabras reconocidas, la alineación, los tiempos elegidos y los dos formatos de subtítulos. La CPU y las versiones de las bibliotecas pueden influir en los resultados. Este comando permite ver las diferencias con la muestra publicada.

```sh
for file in recognition.json alignment.json timings.json subtitles.srt subtitles.vtt; do
  diff -u "docs/demo/$file" "build/live/$file"
done
```

## 4. Replay two exports · Combinar dos exportaciones

Use the following command with existing predictions. It runs without model dependencies. Both files must use seconds from the beginning of the same recording.

Para procesar dos exportaciones existentes basta con Python. Los tiempos de ambos archivos deben expresarse en segundos desde el comienzo de la misma grabación.

```sh
.venv/bin/python -m subtitle_sync align \
  --asr docs/demo/recognition.json \
  --mfa docs/demo/alignment.json \
  --out build/replay
```

## 5. Optional new voice sample · Generar otra locución

Requires FFmpeg on `PATH` and the [davefx voice](https://huggingface.co/rhasspy/piper-voices/tree/c6f97394e50f7b497d4c739188a49a0f1b532767/es/es_ES/davefx/medium). Piper can vary timing across runs. Re-run step 3 with the new file and a different output directory.

Hace falta FFmpeg en `PATH` y la voz davefx. La duración puede cambiar en cada síntesis. Repite el paso 3 con el WAV nuevo y otra carpeta de salida.

```sh
.venv/bin/python -m pip install -e ".[synthesis]"
voice='https://huggingface.co/rhasspy/piper-voices/resolve/c6f97394e50f7b497d4c739188a49a0f1b532767/es/es_ES/davefx/medium'
for file in es_ES-davefx-medium.onnx es_ES-davefx-medium.onnx.json; do
  curl -q -fsSL "$voice/$file" -o "models/$file" || break
done
.venv/bin/python tools/synthesise.py models/es_ES-davefx-medium.onnx build/new.wav
```

## Privacy · Privacidad

Local output contains the transcribed speech. Keep recordings, exports and downloaded models out of the public `docs/` directory. The CLI writes files on your machine and never needs provider credentials.

Los resultados contienen el texto reconocido. Mantén grabaciones, exportaciones y modelos descargados fuera del directorio público `docs/`. El programa guarda los archivos en tu equipo y funciona sin credenciales de proveedores.
