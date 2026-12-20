'use strict';

const $ = id => document.getElementById(id);
const audio = $('audio');
const english = {
  source: 'Code on GitHub',
  kicker: 'Speech recognition · Python',
  title: 'When does each word start?',
  sub: 'Listen to the same audio with timestamps from Whisper and Montreal Forced Aligner (MFA). Listen for the pauses.',
  mfa: 'With MFA', voice: 'Synthetic voice · ES', speed: 'Speed',
  compare: 'Word onset', hint: 'Select a word in the player.',
  listen: 'Play excerpt', download: 'Download',
  about: 'How this demo was made',
  method: 'Piper generated the Spanish speech. Whisper Base produced the transcript and initial timestamps. MFA aligned the text to the audio. The player uses saved outputs.',
  limits: 'A shift in timing measures the difference between methods. Measuring accuracy would require an independent reference.',
  logic: 'Read the Python alignment code ↗',
  original: 'Original experiment with ElevenLabs Scribe',
  history: 'On a separate 21-word recording, I compared Scribe and MFA against an automatic acoustic reference. Mean absolute error fell from 43.2 to 19.1 ms. Timing improved for 12 words, stayed the same for 2 and got worse for 7.',
  caveat: 'These measurements come from one recording. The original audio and transcript remain private.',
  csv: 'Download the 21 error pairs as CSV ↓',
  reproduce: 'Reproduce the experiment ↗'
};
const elements = [...document.querySelectorAll('[data-i]')];
const spanish = Object.fromEntries(elements.map(el => [el.dataset.i, el.textContent]));
let en = new URLSearchParams(location.search).get('lang') === 'en';
let mode = 'subtitle_ms';
let selected = 0;
let words = [];
let buttons = [];
let samples, lengthMs, frame, excerptEnd;
const fmt = ms => (ms / 1000).toFixed(2).replace('.', en ? '.' : ',');
const t = (es, english) => en ? english : es;
const transcript = $('transcript');

function translate() {
  document.documentElement.lang = en ? 'en' : 'es';
  document.title = t('Sincronización de subtítulos', 'Subtitle alignment') + ' · Pablo Salmerón';
  for (const el of elements) el.textContent = (en ? english : spanish)[el.dataset.i];
  $('lang').lang = en ? 'es' : 'en';
  $('lang').textContent = en ? 'ES' : 'EN';
  $('lang').setAttribute('aria-label', t('View in English', 'Ver en español'));
  $('readme').href = 'https://github.com/pablosalme/subtitle-alignment/blob/main/' +
    (en ? 'README.md' : 'README.es.md');
  $('player').setAttribute('aria-label', t('Audio y subtítulos', 'Audio and captions'));
  $('modes').setAttribute('aria-label', t('Fuente de los tiempos', 'Timing source'));
  $('inspector').setAttribute('aria-label', t('Detalle de la palabra', 'Selected word'));
  $('restart').setAttribute('aria-label', t('Volver al inicio', 'Restart'));
  $('seek').setAttribute('aria-label', t('Posición en el audio', 'Audio position'));
  $('rate').setAttribute('aria-label', t('Velocidad', 'Playback speed'));
  controls();
  if (words.length) {
    $('duration').textContent = '/ ' + fmt(lengthMs) + ' s';
    inspect(selected);
    paint();
  }
}

function controls() {
  $('play').classList.toggle('playing', !audio.paused);
  $('play').setAttribute('aria-label', audio.paused ? t('Reproducir', 'Play') : t('Pausa', 'Pause'));
}

function canvas(id) {
  const el = $(id);
  const scale = window.devicePixelRatio || 1;
  const w = el.clientWidth, h = el.clientHeight;
  const ctx = el.getContext('2d');
  if (el.width !== Math.round(w * scale) || el.height !== Math.round(h * scale)) {
    el.width = Math.round(w * scale);
    el.height = Math.round(h * scale);
  }
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return {ctx, w, h};
}

function drawTrack(id, [start, end], color) {
  const {ctx, w, h} = canvas(id);
  ctx.fillStyle = color;
  ctx.fillRect(start / lengthMs * w, 0, Math.max(2, (end - start) / lengthMs * w), h);
}

// The shipped WAV is a canonical mono, 16-bit PCM file. Draw its actual sample peaks.
let peaks = [];
function waveform() {
  const {w} = canvas('wave');
  const n = Math.max(1, Math.floor(w / 4));
  peaks = Array.from({length: n}, (_, i) => {
    let peak = 0;
    for (let j = Math.floor(i * samples.length / n); j < (i + 1) * samples.length / n; j++) {
      peak = Math.max(peak, Math.abs(samples[j] || 0));
    }
    return peak;
  });
  const maximum = Math.max(...peaks, 1);
  peaks = peaks.map(value => Math.sqrt(value / maximum));
}

function drawWave(ms) {
  const {ctx, w, h} = canvas('wave');
  const [a, b] = words[selected][mode];
  const head = w * ms / lengthMs;
  const step = w / peaks.length;
  ctx.fillStyle = 'rgba(255,186,54,0.12)';
  ctx.fillRect(w * a / lengthMs, 0, w * (b - a) / lengthMs, h);
  peaks.forEach((value, i) => {
    const x = step * (i + 0.5);
    const height = Math.max(2, value * (h - 6));
    const here = lengthMs * x / w;
    ctx.fillStyle = x < head ? '#ffba36' : here >= a && here <= b ? '#fcdb91' : '#829da6';
    ctx.fillRect(x - 1, (h - height) / 2, 2.3, height);
  });
  ctx.fillStyle = '#fff';
  ctx.fillRect(Math.min(head, w - 2), 0, 2, h);
}

function inspect(i) {
  selected = i;
  const word = words[i];
  const a = word.asr_ms[0], b = word.subtitle_ms[0];
  buttons.forEach((el, k) => el.setAttribute('aria-pressed', String(i === k)));
  $('selected').textContent = word.text;
  $('rawTime').textContent = fmt(a) + ' s';
  $('alignedTime').textContent = fmt(b) + ' s';
  drawTrack('before', word.asr_ms, '#647f8d');
  drawTrack('after', word.subtitle_ms, '#08766b');
  const delta = Math.abs(b - a);
  const delay = b > a ? t('más tarde', 'later') : t('antes', 'earlier');
  let note = delta ?
    t('Con MFA la palabra empieza ' + delta + ' ms ' + delay + '.',
      'With MFA the word starts ' + delta + ' ms ' + delay + '.') :
    t('Los dos métodos coinciden en el inicio.', 'Both methods agree on the start time.');
  if (word.tokens.join(' ') !== word.text.toLowerCase()) {
    note += t(' El texto «' + word.text + '» se alinea como «' + word.tokens.join(' ') + '».',
      ' The text “' + word.text + '” is aligned as “' + word.tokens.join(' ') + '”.');
  } else if (['llegaremos', 'el'].includes(word.text)) {
    note += t(' Repite el tramo y cambia de método para comparar la pausa.',
      ' Replay the excerpt and switch methods to compare the pause.');
  }
  $('note').textContent = note;
  drawWave(audio.currentTime * 1000);
}

function paint() {
  const ms = audio.currentTime * 1000;
  $('current').textContent = fmt(ms);
  $('seek').value = ms;
  $('seek').setAttribute('aria-valuetext', fmt(ms) + ' s');
  buttons.forEach((el, i) => {
    const [start, end] = words[i][mode];
    el.classList.toggle('speaking', !audio.ended && ms >= start && ms < end);
  });
  drawWave(ms);
}

function tick() {
  if (excerptEnd && audio.currentTime >= excerptEnd) {
    audio.pause();
    excerptEnd = null;
  }
  paint();
  if (!audio.paused) frame = requestAnimationFrame(tick);
}

function warn() {
  $('status').hidden = false;
  $('status').textContent = t('No se pudo reproducir el ejemplo. Descarga el WAV y los subtítulos.',
    'Unable to play the example. Download the WAV and subtitles below.');
}

async function start() {
  try {
    await audio.play();
    $('status').hidden = true;
  } catch (error) {
    if (error.name !== 'AbortError') warn();
  }
}

function modeButton(key) {
  mode = key;
  $('whisper').setAttribute('aria-pressed', String(key === 'asr_ms'));
  $('mfa').setAttribute('aria-pressed', String(key === 'subtitle_ms'));
  if (words.length) paint();
}

function mount() {
  transcript.replaceChildren();
  // Presentation follows the three sentences of the synthetic script in both modes.
  let line;
  words.forEach((word, i) => {
    const first = i === 0 || word.subtitle_ms[0] - words[i-1].subtitle_ms[1] > 350;
    const last = i === words.length - 1 || words[i+1].subtitle_ms[0] - word.subtitle_ms[1] > 350;
    if (first) {
      line = document.createElement('p');
      transcript.append(line);
    }
    const el = document.createElement('button');
    el.type = 'button';
    const text = word.text;
    el.textContent = (first ? text[0].toUpperCase() + text.slice(1) : text) + (last ? '.' : '');
    el.onclick = () => inspect(i);
    line.append(el);
    buttons.push(el);
  });
  $('seek').max = lengthMs;
  $('seek').oninput = () => {
    excerptEnd = null;
    audio.currentTime = Number($('seek').value) / 1000;
    paint();
  };
  $('rate').onchange = () => { audio.playbackRate = Number($('rate').value); };
  $('play').onclick = () => {
    excerptEnd = null;
    if (audio.paused) start(); else audio.pause();
  };
  $('restart').onclick = () => {
    excerptEnd = null;
    audio.currentTime = 0;
    paint();
  };
  $('snippet').onclick = () => {
    const word = words[selected];
    const startMs = Math.min(word.asr_ms[0], word.subtitle_ms[0]);
    const endMs = Math.max(word.asr_ms[1], word.subtitle_ms[1]);
    audio.currentTime = Math.max(0, startMs - 250) / 1000;
    excerptEnd = Math.min(lengthMs, endMs + 220) / 1000;
    start();
  };
  audio.onplay = () => {
    controls();
    cancelAnimationFrame(frame);
    tick();
  };
  audio.onpause = () => {
    cancelAnimationFrame(frame);
    controls();
    paint();
  };
  audio.onseeked = paint;
  audio.onended = () => { excerptEnd = null; controls(); paint(); };
  for (const id of ['seek','play','restart','snippet']) $(id).disabled = false;
  selected = words.findIndex(word => word.text === 'llegaremos');
  if (selected < 0) selected = 0;
  waveform();
  translate();
  new ResizeObserver(() => { waveform(); inspect(selected); }).observe($('wave'));
}

$('lang').onclick = () => {
  en = !en;
  translate();
  const url = new URL(location.href);
  url.searchParams.set('lang', en ? 'en' : 'es');
  history.replaceState(null, '', url);
};
$('whisper').onclick = () => modeButton('asr_ms');
$('mfa').onclick = () => modeButton('subtitle_ms');
translate();
Promise.all([fetch('demo/timings.json').then(r => r.json()),
  fetch('demo/speech.wav').then(r => r.arrayBuffer())])
  .then(([data, wav]) => {
    samples = new Int16Array(wav, 44);
    lengthMs = samples.length / 16;
    words = data;
    mount();
  }).catch(warn);
