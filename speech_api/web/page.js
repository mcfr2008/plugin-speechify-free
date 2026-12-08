import * as api from './api.js';
import { chime } from './chimes.js';
import { LANGUAGES, NOT_APPLIED, PRESETS, loginError, speechProblem, voiceLabel } from './labels.js';
import { announcement, decoded, wav } from './sound.js';

const $ = (id) => document.getElementById(id);
const show = (id, visible) => $(id).classList.toggle('d-none', !visible);
const DRAFT_KEY = 'speech.draft'; // sessionStorage: gone when the tab is closed
const SETTINGS_KEY = 'speech.settings'; // localStorage: each preset's moved sliders, never the text
const SLIDERS = {
  rate: (value) => `${Number(value).toFixed(2)} เท่า`,
  sentencePauseMs: (value) => `${(value / 1000).toFixed(1)} วินาที`,
  volume: (value) => `${value}%`,
};

let presets = [];
let voices = [];
let trial = false;
const touched = new Set(); // the sliders the person moved: only those are sent
let reading; // the request for the words
let making; // the request for the sound
let soundUrl;
let heard = ''; // what the sound on the page was made from
let last; // what is known about that sound

// ---------------------------------------------------------------- which part of the page is shown

function view(name) {
  for (const id of ['loading', 'login', 'failed', 'work']) show(id, id === name);
  show('logout', name === 'work' && !trial);
  if (name === 'login') $('username').focus();
}

async function open() {
  view('loading');
  try {
    const { trial: isTrial, loggedIn } = await api.start();
    trial = isTrial;
    show('trial', trial);
    if (!loggedIn) return view('login');
    await openWork();
  } catch (error) {
    if (!signedOut(error)) {
      $('failed-text').textContent = speechProblem(error.code ?? 'PAGE').text;
      view('failed');
    }
  }
}

// A login that ran out: the login comes back, and what was typed stays.
function signedOut(error) {
  if (error.status !== 401 && error.code !== 'PASSWORD_CHANGE_REQUIRED') return false;
  stop();
  api.logout();
  $('login-error').textContent = error.code === 'PASSWORD_CHANGE_REQUIRED' ? loginError(error.code) : 'หมดเวลาใช้งาน เข้าสู่ระบบอีกครั้ง ข้อความที่พิมพ์ไว้ยังอยู่';
  show('login-error', true);
  view('login');
  return true;
}

async function openWork() {
  const first = !presets.length;
  const [allPresets, allVoices] = await Promise.all([api.getPresets(), api.getVoices()]);
  // Here English is a choice with every preset, so one that always has a second language is not offered.
  presets = allPresets.filter((preset) => !preset.thenLanguage);
  voices = allVoices;
  if (first) fill();
  view('work');
  update();
}

// ---------------------------------------------------------------- the choices

function choices(id, name, options, chosen) {
  $(id).replaceChildren(...options.map(([value, text]) => {
    const label = document.createElement('label');
    label.className = 'form-selectgroup-item';
    const input = Object.assign(document.createElement('input'), {
      type: 'radio', name, value, className: 'form-selectgroup-input', checked: value === chosen,
    });
    const words = Object.assign(document.createElement('span'), { className: 'form-selectgroup-label', textContent: text });
    label.append(input, words);
    return label;
  }));
}

const picked = (name) => document.querySelector(`input[name="${name}"]:checked`)?.value;
const preset = () => presets.find((item) => item.name === picked('preset'));

function fill() {
  const draft = readDraft();
  const spoken = [...new Set(voices.filter((voice) => voice.engines.length).map((voice) => voice.language))];
  const language = spoken.includes(draft.language) ? draft.language : spoken.includes('th-TH') ? 'th-TH' : spoken[0];
  choices('languages', 'language', spoken.map((code) => [code, LANGUAGES[code]?.name ?? code]), language);

  const order = Object.keys(PRESETS);
  const rank = (item) => (order.includes(item.name) ? order.indexOf(item.name) : order.length);
  presets.sort((a, b) => rank(a) - rank(b));
  const wanted = presets.some((item) => item.name === draft.preset) ? draft.preset : presets[0].name;
  choices('presets', 'preset', presets.map((item) => [item.name, PRESETS[item.name]?.name ?? item.name]), wanted);

  $('text').value = draft.text ?? '';
  $('english').value = draft.english ?? '';
  $('then-english').checked = Boolean(draft.thenEnglish);
  fillVoices();
  resetSliders();
}

function fillVoices() {
  const language = picked('language');
  const options = voices.filter((voice) => voice.language === language && voice.engines.length);
  $('voice').replaceChildren(
    new Option('เลือกให้ตามสถานการณ์', ''),
    ...options.map((voice) => new Option(voiceLabel(voice, voices), voice.name)),
  );
}

// The preset's values, or the ones this person chose for it before.
function resetSliders() {
  const kept = readSettings()[preset().name] ?? {};
  touched.clear();
  $('tone').value = '';
  for (const name of ['chime', 'repeat']) $(name).value = preset()[name];
  for (const name of Object.keys(SLIDERS)) {
    $(name).value = preset()[name];
    if (typeof kept[name] === 'number') {
      $(name).value = kept[name]; // the slider keeps it within its limits
      touched.add(name);
    }
  }
}

function moved(name) {
  touched.add(name);
  saveSettings();
  update();
}

// ---------------------------------------------------------------- what is asked for

function request() {
  const overrides = { language: picked('language') };
  if ($('voice').value) overrides.voice = $('voice').value;
  if ($('tone').value) overrides.tone = $('tone').value;
  for (const name of touched) overrides[name] = Number($(name).value);
  return { text: $('text').value.trim(), preset: picked('preset'), overrides };
}

// Never stored by the service: it can't tell whether the text has people's names.
const speechRequest = () => ({ ...request(), cache: false });

const withEnglish = () => picked('language') !== 'en-US' && $('then-english').checked;

// The same settings, with an English voice of the same gender.
function englishRequest() {
  const { preset: name, overrides } = request();
  const first = voices.find((voice) => voice.name === (overrides.voice ?? preset().voice));
  const english = voices.filter((voice) => voice.language === 'en-US' && voice.engines.length);
  const voice = english.find((other) => other.gender === first?.gender) ?? english[0];
  return { text: $('english').value.trim(), preset: name, overrides: { ...overrides, language: 'en-US', ...(voice && { voice: voice.name }) }, cache: false };
}

// The page adds these itself. From the service, a player such as a TV gets only the voice, and adds its own chime.
const extras = () => ({ chime: $('chime').value, repeat: Number($('repeat').value), english: withEnglish() ? englishRequest() : null });
const asked = () => JSON.stringify([speechRequest(), extras()]);

function update() {
  const language = picked('language');
  const body = request();
  const count = $('text').value.length;
  $('text').lang = language;
  $('spoken').lang = language;
  $('text-help').textContent = language === 'th-TH' ? '' : `พิมพ์เป็นภาษา${LANGUAGES[language]?.name ?? language} บริการไม่แปลให้`;
  $('text-count').textContent = `${count.toLocaleString('th-TH')} / 5,000`;
  show('example', Boolean(LANGUAGES[language]));
  show('second', language !== 'en-US');
  show('english-box', withEnglish());
  show('chime-help', $('chime').value === 'alarm');
  $('preset-help').textContent = PRESETS[preset().name]?.help ?? preset().when;
  for (const [name, format] of Object.entries(SLIDERS)) {
    // With another tone the service has its own speed and pause, so a slider nobody moved does not name one.
    const byTone = $('tone').value && name !== 'volume' && !touched.has(name);
    $(`${name}-value`).textContent = byTone ? 'ตามน้ำเสียง' : format($(name).value);
    $(name).setAttribute('aria-valuetext', $(`${name}-value`).textContent);
  }
  show('changed', Boolean(touched.size || $('tone').value));
  for (const button of document.querySelectorAll('[data-rate]')) {
    const chosen = button.dataset.rate ? touched.has('rate') && Number($('rate').value) === Number(button.dataset.rate) : !touched.has('rate');
    button.setAttribute('aria-pressed', String(chosen));
    button.classList.toggle('active', chosen);
  }
  $('listen').disabled = Boolean(making) || !body.text;
  $('spoken').dataset.empty = body.text ? 'กำลังเตรียมคำอ่าน' : 'พิมพ์ข้อความ แล้วคำอ่านจะแสดงตรงนี้';
  if (!making && !soundUrl && $('problem').classList.contains('d-none')) {
    $('status').textContent = body.text ? 'กดฟังเสียงเพื่อเริ่ม' : 'พิมพ์ข้อความก่อน แล้วกดฟังเสียง';
  }
  if (soundUrl && !making) $('status').textContent = soundStatus();
  showFacts();
  saveDraft();
  read();
}

function soundStatus() {
  return asked() === heard
    ? `พร้อมฟัง สร้างเสร็จใน ${(last.totalMs / 1000).toFixed(1)} วินาที`
    : 'คุณแก้ข้อความหรือเสียงแล้ว กดฟังเสียงเพื่อฟังแบบล่าสุด';
}

// ---------------------------------------------------------------- the words that will be spoken

let readTimer;

function read() {
  clearTimeout(readTimer);
  reading?.abort();
  const body = request();
  const english = withEnglish() ? englishRequest() : null;
  $('spoken-english').textContent = ''; // never the words of an earlier text
  show('spoken-english', false);
  if (!body.text) {
    $('spoken').textContent = '';
    $('spoken').setAttribute('aria-busy', 'false');
    show('spoken-error', false);
    return;
  }
  $('spoken').setAttribute('aria-busy', 'true');
  readTimer = setTimeout(async () => {
    const mine = new AbortController();
    reading = mine;
    try {
      const { spoken } = await api.normalize(body, mine.signal);
      if (reading !== mine) return;
      $('spoken').textContent = spoken;
      if (english?.text) {
        const { text, preset: name, overrides } = english;
        const second = await api.normalize({ text, preset: name, overrides }, mine.signal);
        if (reading !== mine) return;
        $('spoken-english').textContent = second.spoken;
        show('spoken-english', true);
      }
      show('spoken-error', false);
    } catch (error) {
      if (error.name === 'AbortError' || reading !== mine || signedOut(error)) return;
      $('spoken').textContent = '';
      $('spoken').dataset.empty = '';
      $('spoken-error').textContent = `แสดงคำอ่านไม่ได้ ${speechProblem(error.code ?? 'PAGE').text}`;
      show('spoken-error', true);
    }
    $('spoken').setAttribute('aria-busy', 'false');
  }, 350);
}

// ---------------------------------------------------------------- the sound

function forgetSound() {
  $('audio').pause();
  $('audio').removeAttribute('src');
  if (soundUrl) URL.revokeObjectURL(soundUrl);
  soundUrl = undefined;
  last = undefined;
  show('result', false);
}

function stop() {
  making?.abort();
  window.speechSynthesis?.cancel();
  $('audio').pause();
}

async function listen() {
  if (making || !request().text) return;
  stop();
  const body = speechRequest();
  const extra = extras();
  const wanted = asked();
  let language = body.overrides.language; // the one being read, for the message when it fails
  if (extra.english && !extra.english.text) {
    forgetSound();
    showProblem('NO_ENGLISH', 'en-US');
    return;
  }
  const mine = new AbortController();
  making = mine;
  forgetSound();
  show('problem', false);
  show('cancel', true);
  $('listen').classList.add('btn-loading');
  $('listen').disabled = true;
  $('status').textContent = 'กำลังสร้างเสียง ข้อความยาวอาจใช้เวลาสักครู่';
  if (window.innerWidth < 992) $('sound').scrollIntoView({ block: 'center' });
  const started = performance.now();
  try {
    const made = await api.speak(body, mine.signal);
    const readings = [[body, made]];
    if (extra.english) {
      language = 'en-US';
      readings.push([extra.english, await api.speak(extra.english, mine.signal)]);
    }
    const whole = await put(readings, extra);
    if (mine.signal.aborted) throw new DOMException('', 'AbortError');
    last = { ...made, blob: whole, totalMs: performance.now() - started, notApplied: made.notApplied.filter((name) => !['chime', 'repeat'].includes(name)) };
    heard = wanted;
    soundUrl = URL.createObjectURL(whole);
    $('audio').src = soundUrl;
    $('download').href = soundUrl;
    $('download').download = `ประกาศ-${body.overrides.language}-${new Date().toISOString().slice(0, 19).replace(/\D/g, '')}.${whole === made.blob ? 'mp3' : 'wav'}`;
    showNotes(readings);
    show('result', true);
    // Refused by some browsers when it took long: the player's own button is there.
    $('audio').play().catch(() => {});
  } catch (error) {
    if (error.name === 'AbortError') $('status').textContent = 'หยุดสร้างเสียงแล้ว';
    else if (!signedOut(error)) showProblem(error.code ?? 'PAGE', language, error.args);
  } finally {
    making = undefined;
    $('listen').classList.remove('btn-loading');
    show('cancel', false);
    $('listen').disabled = !request().text;
    if (soundUrl) $('status').textContent = soundStatus();
    showFacts();
  }
}

// The service's own file when there is nothing to add, or else all of it as one WAV.
async function put(readings, { chime: name, repeat }) {
  if (name === 'none' && repeat === 1 && readings.length === 1) return readings[0][1].blob;
  const sounds = [];
  for (const [, made] of readings) sounds.push(await decoded(made.blob));
  const whole = announcement(chime(name), sounds, repeat, Number($('volume').value) / 100);
  if (!whole) throw new api.ApiError('TOO_LONG');
  return wav(whole);
}

function showNotes(readings) {
  const notes = new Set(readings.flatMap(([body, made]) => notesOf(body, made)));
  $('notes').textContent = [...notes].join(' · ');
  show('notes', notes.size > 0);
}

// A fallback may have another gender, so it is said.
function notesOf(body, made) {
  const notes = [];
  const wanted = voices.find((voice) => voice.name === (body.overrides.voice ?? preset().voice));
  const first = wanted?.language === body.overrides.language ? wanted.engines[0] : undefined;
  if (first && (first.engine !== made.engine || first.voice !== made.engineVoice)) {
    notes.push('เสียงหลักใช้ไม่ได้ จึงอ่านด้วยเสียงสำรอง ซึ่งอาจเป็นคนละเพศ');
  }
  const missing = made.notApplied.filter((name) => !['chime', 'repeat'].includes(name)).map((name) => NOT_APPLIED[name] ?? name);
  if (missing.length) notes.push(`ไฟล์นี้ยังไม่มี${missing.join('และ')}`);
  return notes;
}

function showProblem(code, language, args) {
  const { title, text, browser } = speechProblem(code, language, args);
  // It reads only the first text, so it is not offered instead of two.
  const voice = browser && !withEnglish() && browserVoice(language);
  $('status').textContent = '';
  $('problem-title').textContent = title;
  $('problem-text').textContent = browser && !voice && !withEnglish() ? `${text} เครื่องนี้ไม่มีเสียงของภาษานี้ให้ใช้แทน` : text;
  show('browser-voice', Boolean(voice));
  show('problem', true);
}

// Only a voice on the device itself: the others send the text to their maker over the internet.
const browserVoice = (language) => window.speechSynthesis?.getVoices()
  .find((voice) => voice.localService && voice.lang.replace('_', '-').split('-')[0] === language.split('-')[0]);

async function speakInBrowser() {
  const body = request();
  const language = body.overrides.language;
  const voice = browserVoice(language);
  if (!body.text || !voice) return;
  let text = body.text;
  // The same words as the service would say; as written when even those can't be asked for.
  try { text = (await api.normalize(body)).spoken; } catch (error) { if (signedOut(error)) return; }
  const said = new SpeechSynthesisUtterance(text);
  Object.assign(said, { voice, lang: voice.lang, rate: Number($('rate').value), volume: $('volume').value / 100 });
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(said);
  $('status').textContent = 'กำลังอ่านด้วยเสียงของเบราว์เซอร์ หนึ่งรอบ ไม่มีเสียงนำ';
  said.onend = () => { $('status').textContent = 'อ่านด้วยเสียงของเบราว์เซอร์จบแล้ว'; };
}

// ---------------------------------------------------------------- for developers

const command = () => {
  const body = JSON.stringify(speechRequest()).replaceAll("'", "'\\''");
  return `curl '${new URL('../api/v1/speech', location.href)}' \\\n  -H "Authorization: Bearer $TOKEN" \\\n  --json '${body}' \\\n  -o speech.mp3`;
};

function showFacts() {
  const current = last && asked() === heard;
  const facts = last
    ? [
        ['เครื่องเสียง', `${last.engine} / ${last.engineVoice}`],
        ['เริ่มตอบใน', `${Math.round(last.firstMs).toLocaleString('th-TH')} มิลลิวินาที`],
        ['เสร็จใน', `${Math.round(last.totalMs).toLocaleString('th-TH')} มิลลิวินาที`],
        ['ขนาดไฟล์', `${Math.ceil(last.blob.size / 1024).toLocaleString('th-TH')} KB`],
        ['ไม่อยู่ในเสียง', last.notApplied.join(', ') || 'ไม่มี'],
        ...(current ? [] : [['หมายเหตุ', 'ค่าข้างบนเป็นของเสียงก่อนแก้']]),
      ]
    : [['เครื่องเสียง', 'แสดงหลังสร้างเสียง']];
  $('facts').replaceChildren(...facts.flatMap(([name, value]) => [
    Object.assign(document.createElement('dt'), { textContent: name }),
    Object.assign(document.createElement('dd'), { textContent: value }),
  ]));
  $('command').textContent = command();
}

async function copyCommand() {
  const words = $('copy').querySelector('span');
  try {
    await navigator.clipboard.writeText(command());
    words.textContent = 'คัดลอกแล้ว';
  } catch {
    getSelection().selectAllChildren($('command'));
    words.textContent = 'เลือกคำสั่งให้แล้ว กดคัดลอกเอง';
  }
  setTimeout(() => { words.textContent = 'คัดลอกคำสั่ง'; }, 3000);
}

// ---------------------------------------------------------------- the draft, and the theme

function readDraft() {
  try { return JSON.parse(sessionStorage.getItem(DRAFT_KEY)) ?? {}; } catch { return {}; }
}

function saveDraft() {
  try {
    sessionStorage.setItem(DRAFT_KEY, JSON.stringify({
      text: $('text').value, language: picked('language'), preset: picked('preset'), english: $('english').value, thenEnglish: $('then-english').checked,
    }));
  } catch { /* not kept */ }
}

function readSettings() {
  try { return JSON.parse(localStorage.getItem(SETTINGS_KEY)) ?? {}; } catch { return {}; }
}

function saveSettings() {
  const { [preset().name]: _, ...others } = readSettings();
  const mine = Object.fromEntries([...touched].map((name) => [name, Number($(name).value)]));
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(touched.size ? { ...others, [preset().name]: mine } : others));
  } catch { /* for this page only */ }
}

function showTheme() {
  const dark = document.documentElement.dataset.bsTheme === 'dark';
  $('theme').querySelector('span').textContent = dark ? 'โหมดสว่าง' : 'โหมดมืด';
  $('theme').querySelector('use').setAttribute('href', dark ? '#i-sun' : '#i-moon');
}

// ---------------------------------------------------------------- what the person does

$('text').addEventListener('input', update);
$('english').addEventListener('input', update);
for (const id of ['voice', 'chime', 'repeat', 'then-english']) $(id).addEventListener('change', update);
$('tone').addEventListener('change', update);
$('languages').addEventListener('change', () => {
  $('spoken').textContent = ''; // not the other language's words while the new ones are asked for
  fillVoices();
  update();
});
$('presets').addEventListener('change', () => { resetSliders(); update(); });
for (const name of Object.keys(SLIDERS)) {
  $(name).addEventListener('input', () => moved(name));
}
for (const button of document.querySelectorAll('[data-rate]')) {
  button.addEventListener('click', () => {
    if (button.dataset.rate) {
      $('rate').value = button.dataset.rate;
      return moved('rate');
    }
    $('rate').value = preset().rate;
    touched.delete('rate');
    saveSettings();
    update();
  });
}
$('reset').addEventListener('click', () => { touched.clear(); saveSettings(); resetSliders(); update(); });

$('example').addEventListener('click', () => {
  const { example } = LANGUAGES[picked('language')];
  const examples = Object.values(LANGUAGES).map((language) => language.example);
  const written = $('text').value.trim();
  // Nothing typed is lost: the person's own text is replaced only after they say so.
  if (written && !examples.includes(written) && !window.confirm('แทนข้อความที่พิมพ์ไว้ด้วยข้อความตัวอย่างใช่ไหม')) return;
  $('text').value = example;
  update();
});

$('form').addEventListener('submit', (event) => { event.preventDefault(); listen(); });
$('text').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); listen(); }
});
$('cancel').addEventListener('click', () => making?.abort());
$('browser-voice').addEventListener('click', speakInBrowser);
$('copy').addEventListener('click', copyCommand);
$('retry').addEventListener('click', open);

$('login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const username = $('username').value;
  const password = $('password').value;
  show('login-error', false);
  if (!username.trim() || !password) {
    $('login-error').textContent = 'ใส่ชื่อผู้ใช้และรหัสผ่านให้ครบ';
    show('login-error', true);
    $(username.trim() ? 'password' : 'username').focus();
    return;
  }
  $('login-submit').disabled = true;
  $('login-submit').classList.add('btn-loading');
  try {
    await api.login(username, password);
    $('password').value = '';
    await openWork();
  } catch (error) {
    if (!signedOutAfterLogin(error)) {
      $('login-error').textContent = loginError(error.code, error.args);
      show('login-error', true);
    }
  } finally {
    $('login-submit').disabled = false;
    $('login-submit').classList.remove('btn-loading');
  }
});

// The login worked but this service refuses its token: not the same as a wrong password.
function signedOutAfterLogin(error) {
  if (error.code !== 'UNAUTHORIZED' && error.code !== 'SESSION_REVOKED') return false;
  api.logout();
  $('login-error').textContent = 'เข้าสู่ระบบได้ แต่บริการเสียงไม่รับการเข้าสู่ระบบนี้ แจ้งผู้ดูแลระบบให้ตรวจว่า Jwt__Key ตรงกับ Core.Users';
  show('login-error', true);
  return true;
}

$('logout').addEventListener('click', () => {
  stop();
  forgetSound();
  api.logout();
  // Whoever uses this computer next must not see the text.
  $('text').value = '';
  $('english').value = '';
  $('then-english').checked = false;
  $('spoken').textContent = '';
  $('spoken-english').textContent = '';
  show('problem', false);
  try { sessionStorage.removeItem(DRAFT_KEY); } catch { /* nothing kept */ }
  show('login-error', false);
  view('login');
});

$('theme').addEventListener('click', () => {
  const next = document.documentElement.dataset.bsTheme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.bsTheme = next;
  try { localStorage.setItem('tabler-theme', next); } catch { /* for this page only */ }
  showTheme();
});

window.speechSynthesis?.getVoices(); // some browsers load their voices only after the first question
showTheme();
open();
