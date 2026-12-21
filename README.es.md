# Reconocimiento de voz y sincronización de subtítulos

**[Probar la demo con audio](https://pablosalme.github.io/subtitle-alignment/)** · [Read in English](README.md) · [ElevenLabs Scribe](#elevenlabs-scribe) · [Código en Python](subtitle_sync/alignment.py) · [Instalar los modelos](MODELS.md)

La transcripción puede ser correcta y el subtítulo aparecer en mitad de una pausa. En este ejemplo de siete segundos, Whisper sitúa el inicio de *llegaremos* en **4,48 s**. Montreal Forced Aligner (MFA) lo sitúa en **5,60 s**. Selecciona la palabra en el reproductor, escucha el tramo y cambia de método.

El reproductor resalta el mismo texto sobre el mismo audio. La diferencia de 1,12 s indica cuánto se ha desplazado la palabra. Para medir el error haría falta una referencia independiente.

## Reproducir los subtítulos en menos de un minuto

Solo necesitas Git y Python 3.10 o posterior. Una vez descargado el repositorio, el ejemplo usa la biblioteca estándar y las salidas guardadas de los modelos. Funciona sin conexión, cuentas ni claves de API.

```sh
git clone https://github.com/pablosalme/subtitle-alignment.git
cd subtitle-alignment
python3 -m subtitle_sync demo
python3 -m unittest discover -s tests -q
```

El programa relaciona las 13 palabras del subtítulo con las 15 de la locución y escribe tres subtítulos en `build/demo/`. Puedes consultar los archivos [SRT](docs/demo/subtitles.srt), [WebVTT](docs/demo/subtitles.vtt) y [las decisiones por palabra](docs/demo/timings.json). Para volver a transcribir el [WAV](docs/demo/speech.wav) y ejecutar MFA en CPU, sigue la [guía de modelos](MODELS.md).

## ElevenLabs Scribe

En el editor original usé Scribe v2 para transcribir grabaciones. El [adaptador en Python](subtitle_sync/scribe.py) pide tiempos por palabra en español con el [SDK de ElevenLabs](https://elevenlabs.io/docs/es/api-reference/speech-to-text/convert). Solo conserva las palabras y sus intervalos. La demo del navegador utiliza Whisper.

La [prueba de integración](tests/test_scribe.py) ejecuta el SDK real con un transporte HTTP en memoria. Comprueba los campos de la petición, devuelve una respuesta simulada para la primera frase y une `50` y `%` para alinearlos con «cincuenta por ciento». Rechaza palabras sin tiempos o con solapamientos. Los tiempos ficticios sirven para probar el código, sin medir la precisión del modelo.

Una vez instaladas las dependencias opcionales, la prueba funciona sin cuenta, conexión ni créditos.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[scribe]"
.venv/bin/python -m unittest discover -s tests -p test_scribe.py -v
```

La prueba utiliza un cliente simulado. Si se llama al adaptador con un cliente conectado, el audio se envía a ElevenLabs y puede generar costes. El reproductor y los comandos habituales funcionan sin ese adaptador.

## El problema técnico

El subtítulo muestra **50%**. El alineador recibe **cincuenta por ciento**. Asignar un intervalo a cada palabra escrita desplazaría todas las que vienen después.

1. [Leer la transcripción](subtitle_sync/words.py). El programa admite una exportación con tiempos por palabra o puede [ejecutar faster-whisper en local](subtitle_sync/local.py). Valida el orden y convierte los segundos a milisegundos enteros.
2. [Reconstruir la pronunciación](subtitle_sync/spanish.py). Se conserva el texto que verá el espectador. En este audio, las tres palabras que corresponden a `50%` ocupan el intervalo entre 1,24 y 2,38 s.
3. [Alinear y comprobar](subtitle_sync/alignment.py). Se divide el audio al encontrar pausas de más de 350 ms o al alcanzar el límite de 14 s por frase. Los intervalos vuelven a la escala temporal del audio completo. Solo se aceptan si coincide toda la secuencia de palabras pronunciadas.
4. [Generar los subtítulos](subtitle_sync/captions.py). Se recupera el formato escrito, se separan las frases por sus pausas y se equilibra la longitud de las líneas. Para cada palabra quedan registrados ambos intervalos, el método elegido y el motivo de cualquier descarte.

Si el alineador sustituye *por* por una palabra desconocida, el recuento sigue cuadrando. Las [pruebas](tests/test_alignment.py) muestran por qué se conservan los tiempos originales de esa frase. La siguiente aún puede aprovechar la alineación. Los intervalos inválidos y los fallos de ejecución de los modelos detienen el proceso.

## Qué ocurrió en el editor original

Diseñé un [flujo de edición de vídeo](https://github.com/pablosalme/portfolio-pabsalme/blob/efb76ca6b91d39830708d0d1e17f17fd2bff292e/src/content/proyectos/es/editor-video.md) para grabaciones de OBS y dirigí su implementación con Claude Code. El editor utilizaba ElevenLabs Scribe para transcribir el audio. Esta adaptación independiente utiliza voz sintética, Whisper en local y una comprobación más estricta de las palabras. La versión pública se preparó con asistencia de IA para programar.

En **otra grabación de 21 palabras**, comparé los tiempos de inicio de ambos métodos con una misma referencia acústica automática. Para recalcular los resultados a partir de los [pares de errores absolutos](docs/demo/word-errors.csv), ejecuta `python3 -m subtitle_sync evaluate`.

| Error en el inicio de la palabra | Scribe | Tras aplicar MFA |
| --- | ---: | ---: |
| Error absoluto medio | 43,19 ms | 19,10 ms |
| Mediana del error absoluto | 19 ms | 17 ms |
| Palabra 7 | 147 ms | 3 ms |
| Palabra 14 | 5 ms | 35 ms |

**Mejoraron 12 palabras, 2 quedaron igual y 7 empeoraron.** Unos pocos cambios grandes explican buena parte de la caída de la media. Una sola toma no permite generalizar el resultado ni comparar Scribe con Whisper. Las [mediciones publicadas](https://github.com/pablosalme/portfolio-pabsalme/blob/efb76ca6b91d39830708d0d1e17f17fd2bff292e/src/components/casos/tiempos.ts) permiten verificar los cálculos. Para reconstruir la referencia haría falta la grabación original, que sigue siendo privada.

## Alcance y privacidad

La demo utiliza un [guion breve](tools/synthesise.py) convertido en audio localmente con [Piper](https://github.com/OHF-Voice/piper1-gpl) y la [voz española davefx](https://huggingface.co/rhasspy/piper-voices/blob/c6f97394e50f7b497d4c739188a49a0f1b532767/es/es_ES/davefx/medium/MODEL_CARD). Los únicos datos incluidos son el ejemplo sintético y las parejas de errores numéricos. Quedan fuera los pesos de los modelos, las grabaciones y transcripciones originales y el historial del editor.

La demo está pensada para una sola voz en español. La normalización cubre números y porcentajes habituales. Las fechas, las siglas, las conversaciones y el ruido de fondo requieren pruebas adicionales. Los resultados locales contienen las palabras transcritas. Guárdalos fuera de `docs/` y revisa los datos antes de compartirlos.
