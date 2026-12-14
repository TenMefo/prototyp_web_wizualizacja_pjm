import {POZY} from './pozy.mjs';
import {makeTransition} from './silnik.mjs';

const DWUZNAKI = new Set(['CH', 'CZ', 'RZ', 'SZ']);
export const LIMIT = 60;
const ease = (t) => t * t * (3 - 2 * t);
const SIGN_TRAVEL = .65;

export function podzielTekst(value) {
  const normalized = value.normalize('NFC').trim().toLocaleUpperCase('pl');
  const characters = [...normalized];
  if (!characters.length) throw new Error('Wpisz słowo do przeliterowania.');
  if (characters.length > LIMIT) throw new Error('Wpisz maksymalnie ' + LIMIT + ' znaków.');
  const words = normalized.split(/[\s-]+/u).filter(Boolean);
  if (!words.length) throw new Error('Wpisz przynajmniej jedną literę.');
  return words.map((word) => {
    const letters = [...word];
    const tokens = [];
    for (let i = 0; i < letters.length; i++) {
      const pair = letters[i] + (letters[i + 1] ?? '');
      if (DWUZNAKI.has(pair)) {
        tokens.push(pair);
        i++;
      } else {
        if (!Object.hasOwn(POZY, letters[i])) throw new Error('Nieobsługiwany znak „' + letters[i] + '”. Użyj liter, spacji lub łączników.');
        tokens.push(letters[i]);
      }
    }
    return tokens;
  });
}

// Przesunięcia dłoni w jednostkach modelu, obrót nadgarstka w stopniach.
// Kierunki własne znaków pochodzą z referencji.
const down = [[0, 0, 0], [0, -3.8, 0]];
const arc = [[0, 0, 0], [-.8, -1.8, 7], [-2.6, -2.1, 10], [-4.2, -.4, 4]];
const zigzag = [[0, 0, 0], [-3.3, 0, 0], [.2, -1.5, 0], [-3.3, -2.8, 0]];
const motion = {
  Ą: arc, Ć: down, CH: down, CZ: [[0, 0, 0], [3.6, -1.1, -5]],
  D: [[0, 0, 0], [-.9, .05, 8], [-1.8, .7, 13]],
  Ę: arc,
  F: [[0, 0, 0], [-.85, -.35, 7], [-1.2, -3.4, 3]],
  G: [[0, 0, 0], [.65, .4, -7], [1.6, -.8, -10]],
  H: down,
  J: [[0, 0, 0], [-.4, -2.5, 1], [.65, -3.6, -3], [1.5, -2.2, -10]],
  K: [[0, 0, 0], [-1.6, -.7, 10], [-2.2, -2.7, 15]],
  Ł: [[0, 0, 0], [-4.0, 0, 0]], Ń: down, Ó: down, RZ: zigzag, Ś: down,
  SZ: [[0, 0, 0], [4.0, 0, 0]], Z: zigzag,
  Ź: [...zigzag, [-3.3, -5.1, 0]], Ż: [...zigzag, [-1.5, -2.7, 0], [-1.5, -.55, 0]],
};

export const czyZnakWRuchu = (letter) => Object.hasOwn(motion, letter);

function sample(points, t) {
  const position = t * (points.length - 1);
  const index = Math.min(points.length - 2, Math.floor(position));
  const u = ease(position - index);
  return points[index].map((value, i) => value + (points[index + 1][i] - value) * u);
}

function adjust(frame, [x, y, angle], z = 0) {
  frame.offset[0] += x * SIGN_TRAVEL;
  frame.offset[1] += y * SIGN_TRAVEL;
  frame.offset[2] += z;
  const half = angle * Math.PI / 360;
  // Dodatkowy obrót względem osi obserwatora
  if (angle) {
    const rotation = frame.wrist.clone().set(0, 0, Math.sin(half), Math.cos(half));
    frame.wrist.premultiply(rotation);
    frame.frontWrist.premultiply(rotation);
  }
  if (frame.support) {
    frame.support.offset[0] -= x * SIGN_TRAVEL;
    frame.support.offset[1] += y * SIGN_TRAVEL;
    frame.support.offset[2] += z;
  }
  return frame;
}

export function przygotujSlowa(words) {
  const tokens = words.flatMap((list, word) =>
    list.map((letter, index) => ({letter, word, index})));
  const segments = [];
  const starts = [];
  const ends = [];
  let length = 0;
  function append(ms, index, draw) {
    segments.push({start: length, end: length + ms, index, draw});
    length += ms;
  }

  tokens.forEach(({letter, word, index}, i) => {
    const pose = POZY[letter];
    const previous = tokens[i - 1];
    if (previous) {
      const gap = previous.word !== word;
      const movement = motion[previous.letter];
      const position = movement?.at(-1) ?? [0, 0, 0];
      const oldPose = POZY[previous.letter];
      if (gap) {
        const hold = makeTransition(oldPose, oldPose);
        append(440, i - 1, () => adjust(hold(0), position));
      }
      const transfer = makeTransition(oldPose, pose);
      const repeat = !gap && previous.letter === letter;
      append(repeat ? 320 : 265, i - 1, (t) => {
        const movement = position.map((v) => v * (1 - ease(t)));
        const envelope = repeat ? Math.sin(Math.PI * t) ** 2 : 0;
        // Krótki, czytelny odskok w obie strony między identycznymi literami.
        // Oś i układ palców pozostają bez zmian, a impuls zaczyna i kończy się w zerze.
        movement[0] += 2.8 * envelope * Math.sin(2 * Math.PI * t);
        movement[1] += .65 * envelope;
        return adjust(transfer(t), movement, -.25 * envelope);
      });
    }
    starts[i] = length;
    const hold = makeTransition(pose, pose);
    const movement = motion[letter];
    if (movement) {
      append(120, i, () => hold(0));
      append(380, i, (t) => adjust(hold(0), sample(movement, t)));
    }
    append(movement ? 155 : index === 0 && i === 0 ? 410 : 335, i,
      () => adjust(hold(0), movement?.at(-1) ?? [0, 0, 0]));
    ends[i] = length;
  });

  return {
    length, tokens, starts, ends,
    at(time) {
      const moment = Math.max(0, Math.min(time, length));
      const seg = segments.find(({end}) => moment < end) ?? segments.at(-1);
      return {frame: seg.draw((moment - seg.start) / (seg.end - seg.start)), index: seg.index};
    },
  };
}
