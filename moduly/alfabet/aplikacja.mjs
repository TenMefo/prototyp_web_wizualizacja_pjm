import {createStage, makeTransition} from './silnik.mjs';
import {POZY} from './pozy.mjs';
import {czyZnakWRuchu, LIMIT, podzielTekst, przygotujSlowa} from './literowanie.mjs';

const get = (id) => document.getElementById(id);
const from = get('od');
const to = get('do');
const play = get('odtworz');
const reset = get('poczatek');
const swap = get('zamien');
const seek = get('czas');
const speed = get('tempo');
const wordSpeed = get('tempo-slowo');
const status = get('komunikat');
const camera = get('widok');
const input = get('slowo');
const form = get('formularz-slowa');
const errorBox = get('bledy-slowa');
const tokens = get('znaki');
const canvas = get('gest');
const previous = get('wstecz');
const next = get('dalej');
const repeat = get('powtorz');
const repeatLoop = get('petla');
const watermark = get('znak-wodny');
const grid = get('kafelki');
const locale = new Intl.NumberFormat('pl-PL', {maximumFractionDigits: 2});
const cards = new Map();
let appliedText = '';
let repeatEnd = null;
let highlighted = null;
let view;
let pair;
let timeline;
let mode = 'slowa';
let progress = 0;
let tickId = 0;
let previousTime;
let lastToken = -1;

for (const select of [from, to]) {
  for (const letter of Object.keys(POZY)) select.add(new Option(letter, letter));
}
from.value = 'A';
to.value = 'B';

function activeLetter(index) {
  if (index === lastToken) return;
  tokens.children[lastToken]?.removeAttribute('aria-current');
  const chip = tokens.children[index];
  chip.setAttribute('aria-current', 'step');
  const {letter} = timeline.tokens[index];
  get('para').textContent = (index + 1) + ' / ' + timeline.tokens.length;
  watermark.textContent = letter;
  get('opis-znaku').textContent = letter === 'A' ? 'Zamknięta dłoń, kciuk przy boku.'
    : czyZnakWRuchu(letter) ? 'Znak z ruchem' : '';
  cards.get(highlighted)?.setAttribute('aria-pressed', 'false');
  cards.get(letter)?.setAttribute('aria-pressed', 'true');
  highlighted = letter;
  previous.disabled = index === 0;
  next.disabled = index === timeline.tokens.length - 1;
  canvas.setAttribute('aria-label', 'Znak ' + letter + ', ' + (index + 1) + ' z ' + timeline.tokens.length);
  const scroll = chip.getBoundingClientRect();
  const rail = tokens.getBoundingClientRect();
  if (scroll.right > rail.right || scroll.left < rail.left) {
    tokens.scrollLeft += scroll.left - rail.left - 7;
  }
  lastToken = index;
}

function show(t) {
  progress = t;
  let frame;
  if (mode === 'slowa') {
    const result = timeline.at(t * timeline.length);
    activeLetter(result.index);
    frame = result.frame;
  } else {
    frame = pair(t);
  }
  view.draw(canvas, frame, Number(camera.value));
  seek.value = String(Math.round(t * 1000));
  const total = mode === 'slowa' ? timeline.length : Number(speed.value);
  const seconds = Math.floor(total * t / 1000);
  const elapsed = Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
  get('procent').value = elapsed + ' / ' + locale.format(Math.round(total / 100) / 10) + ' s';
  seek.setAttribute('aria-valuetext', String(Math.round(t * 100)) + '%');
}

function pause() {
  if (tickId) cancelAnimationFrame(tickId);
  tickId = 0;
  previousTime = undefined;
  repeatEnd = null;
  play.textContent = '▶ Odtwórz';
}

function setControls(disabled) {
  play.disabled = reset.disabled = seek.disabled = repeat.disabled = disabled;
}

function choosePair() {
  if (!view || mode !== 'pary') return;
  pause();
  const a = from.value;
  const b = to.value;
  get('para').textContent = a + ' → ' + b;
  watermark.textContent = a;
  get('opis-znaku').textContent = '';
  canvas.setAttribute('aria-label', 'Dłoń w przejściu ' + a + ' do ' + b);
  const first = POZY[a];
  const last = POZY[b];
  view.draw(get('podglad-od'), makeTransition(first, first)(0));
  view.draw(get('podglad-do'), makeTransition(last, last)(0));
  pair = makeTransition(first, last);
  show(0);
  setControls(first === last);
  status.textContent = first === last ? 'Oba znaki mają tę samą pozę dłoni.' : '';
}

function chooseWord(autoplay = false) {
  if (!view || mode !== 'slowa') return;
  pause();
  countInput();
  let words;
  try {
    words = podzielTekst(input.value);
  } catch (error) {
    input.setAttribute('aria-invalid', 'true');
    errorBox.textContent = error.message;
    input.focus();
    return;
  }
  input.removeAttribute('aria-invalid');
  errorBox.textContent = '';
  appliedText = input.value;
  timeline = przygotujSlowa(words);
  status.textContent = '';
  tokens.replaceChildren(...timeline.tokens.map(({letter, word, index}) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = letter;
    button.classList.toggle('nastepne-slowo', word > 0 && index === 0);
    return button;
  }));
  lastToken = -1;
  tokens.scrollLeft = 0;
  show(0);
  setControls(false);
  if (autoplay) startPlayback();
}

function tick(now) {
  const elapsed = previousTime === undefined ? 0 : Math.min(64, now - previousTime);
  previousTime = now;
  const step = mode === 'slowa' ? elapsed * Number(wordSpeed.value) / timeline.length : elapsed / Number(speed.value);
  const limit = repeatEnd ?? 1;
  show(Math.min(limit, progress + step));
  if (progress >= limit && (repeatEnd !== null || !repeatLoop.checked)) {
    pause();
    return;
  }
  if (progress === 1) show(0);
  tickId = requestAnimationFrame(tick);
}

function startPlayback() {
  if (play.disabled) return;
  if (progress === 1) show(0);
  play.textContent = 'Ⅱ Pauza';
  tickId = requestAnimationFrame(tick);
}

function changeMode(targetMode) {
  if (mode === targetMode) return;
  pause();
  mode = targetMode;
  const words = mode === 'slowa';
  get('panel-slowa').hidden = !words;
  get('panel-pary').hidden = words;
  get('tryb-slowa').setAttribute('aria-pressed', words);
  get('tryb-pary').setAttribute('aria-pressed', !words);
  get('tempo-label').hidden = speed.hidden = words;
  get('tempo-slowo-label').hidden = wordSpeed.hidden = get('tempo-wartosc').hidden = !words;
  get('sekwencja').hidden = previous.hidden = next.hidden = repeat.hidden = !words;
  if (words && timeline) {
    lastToken = -1;
    status.textContent = '';
    show(0);
    setControls(false);
  } else if (words) chooseWord();
  else choosePair();
}

play.addEventListener('click', () => {
  if (tickId) pause();
  else if (mode === 'slowa' && input.value !== appliedText) chooseWord(true);
  else startPlayback();
});
reset.addEventListener('click', () => {
  pause();
  show(0);
});
seek.addEventListener('input', () => {
  pause();
  show(Number(seek.value) / 1000);
});
swap.addEventListener('click', () => {
  [from.value, to.value] = [to.value, from.value];
  choosePair();
});
tokens.addEventListener('click', (event) => {
  const chip = event.target.closest('button');
  if (!chip || !timeline) return;
  jumpTo([...tokens.children].indexOf(chip));
});

function jumpTo(index) {
  if (!timeline || index < 0 || index >= timeline.tokens.length) return;
  pause();
  show((timeline.starts[index] + 0.001) / timeline.length);
}

previous.addEventListener('click', () => jumpTo(lastToken - 1));
next.addEventListener('click', () => jumpTo(lastToken + 1));
repeat.addEventListener('click', () => {
  const index = lastToken;
  jumpTo(index);
  repeatEnd = (timeline.ends[index] - 0.001) / timeline.length;
  startPlayback();
});
get('lustro').addEventListener('change', (event) => {
  canvas.classList.toggle('odwrocony', event.target.checked);
});
wordSpeed.addEventListener('input', () => {
  get('tempo-wartosc').value = locale.format(Number(wordSpeed.value)) + '×';
});
speed.addEventListener('change', () => { if (view && mode === 'pary') show(progress); });

function countInput() {
  get('licznik').textContent = [...input.value.normalize('NFC')].length + ' / ' + LIMIT;
}

function buildAlphabet() {
  for (const [letter, pose] of Object.entries(POZY)) {
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('aria-label', 'Znak ' + letter);
    button.setAttribute('aria-pressed', 'false');
    const name = document.createElement('strong');
    name.textContent = letter;
    const thumb = document.createElement('canvas');
    thumb.width = thumb.height = 120;
    thumb.setAttribute('aria-hidden', 'true');
    button.append(thumb, name);
    if (czyZnakWRuchu(letter)) {
      const mark = document.createElement('span');
      mark.className = 'ruch';
      mark.textContent = '↝';
      mark.setAttribute('aria-hidden', 'true');
      button.append(mark);
    }
    view.draw(thumb, makeTransition(pose, pose)(0));
    button.addEventListener('click', () => {
      changeMode('slowa');
      input.value = letter;
      chooseWord(true);
      const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      canvas.scrollIntoView({block: 'nearest', behavior: reduceMotion ? 'instant' : 'smooth'});
    });
    cards.set(letter, button);
    grid.append(button);
  }
}

document.querySelector('.filtry').addEventListener('click', (event) => {
  const choice = event.target.closest('[data-filtr]');
  if (!choice) return;
  for (const button of choice.parentElement.children) button.setAttribute('aria-pressed', button === choice);
  const filter = choice.dataset.filtr;
  for (const [letter, card] of cards) {
    card.hidden = filter !== 'all' && czyZnakWRuchu(letter) !== (filter === 'motion');
  }
});
form.addEventListener('submit', (event) => {
  event.preventDefault();
  chooseWord(true);
});
document.querySelector('.przyklady').addEventListener('click', (event) => {
  const button = event.target.closest('button');
  if (!button) return;
  input.value = button.value;
  chooseWord();
});
input.addEventListener('input', () => {
  countInput();
  input.removeAttribute('aria-invalid');
  errorBox.textContent = '';
});
get('tryb-slowa').addEventListener('click', () => changeMode('slowa'));
get('tryb-pary').addEventListener('click', () => changeMode('pary'));
from.addEventListener('change', choosePair);
to.addEventListener('change', choosePair);
window.addEventListener('pagehide', pause);
camera.addEventListener('change', () => {
  if (view && (mode === 'slowa' ? timeline : pair)) show(progress);
});
status.textContent = 'Wczytuję model dłoni…';
try {
  const response = await fetch(new URL('./dlon.json', import.meta.url));
  if (!response.ok) throw new Error('Nie można wczytać modelu dłoni.');
  view = createStage(await response.json());
  buildAlphabet();
  get('literuj').disabled = false;
  if (mode === 'slowa') chooseWord();
  else choosePair();
} catch (error) {
  status.textContent = 'Nie można uruchomić podglądu 3D. Sprawdź obsługę WebGL w przeglądarce.';
  console.error(error);
}
