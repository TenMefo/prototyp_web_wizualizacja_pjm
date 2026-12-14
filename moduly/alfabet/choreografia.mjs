import {POZY} from './pozy.mjs';

const key = (t, rotation, thumb, digits, spread, bend, lift) =>
  ({t, rotation, thumb, digits, spread, bend, lift});
const end = (t, pose) => ({t, ...pose, bend: 0, lift: 0});
const fist = [75, 88, 62];

// Każda klatka opisuje pozycje kości; długości segmentów są zapisane w modelu.
const tracks = new Map([
  [POZY.B, [
    key(.22, [9,-16,-8], [1,7,8,24], [[70,77,48],[74,81,54],[75,86,58],[77,89,61]], [0,0,0,0], 4, .11),
    key(.53, [8,-6,-4], [8,14,9,21], [[38,50,27],[47,55,29],[52,64,34],[58,66,40]], [4,1,-1,-2], 8, .36),
    key(.79, [4,8,3], [19,23,12,28], [[8,10,5],[10,15,9],[15,20,9],[20,27,13]], [6,3,-1,-5], 3, .19),
  ]],
  [POZY.M, [
    key(.27, [10,24,-25], [1,8,8,28], [[64,75,50],[69,82,53],[72,84,58],fist], [0,0,0,0], 8, .3),
    key(.56, [6,100,-63], [0,6,6,12], [[34,43,23],[43,51,25],[49,57,30],[66,86,57]], [4,2,0,0], 7, .6),
    key(.81, [2,147,-81], [0,7,7,9], [[9,12,5],[12,15,7],[16,19,11],[60,83,49]], [6,3,-1,0], 2, .2),
  ]],
  [POZY.F, [
    key(.22, [8,-21,-8], [1,7,7,22], [[68,77,50],[66,77,48],[71,82,55],fist], [0,1,2,3], 4, .08),
    key(.48, [6,-25,-6], [6,10,8,21], [[54,62,41],[36,55,36],[44,63,38],[51,70,42]], [1,5,10,17], 6, .3),
    key(.74, [2,-26,-4], [12,13,12,32], [[42,49,34],[8,14,8],[11,17,9],[15,22,13]], [2,8,16,26], 3, .18),
  ]],
]);

function slope(before, after) {
  return before * after > 0 ? 2 * before * after / (before + after) : 0;
}

function curve(values, times) {
  const speeds = values.slice(1).map((v, i) => (v - values[i]) / (times[i + 1] - times[i]));
  const tangents = [0, ...speeds.slice(1).map((v, i) => slope(speeds[i], v)), 0];
  return (i, t) => {
    const span = times[i + 1] - times[i];
    const u = (t - times[i]) / span;
    const a = values[i], b = values[i + 1];
    return a + (b - a) * u * u * (3 - 2 * u)
      + span * (tangents[i] * u * (1 - u) ** 2 + tangents[i + 1] * u * u * (u - 1));
  };
}

export function authoredTrack(from, to) {
  const reverse = to === POZY.A;
  if (from !== POZY.A && !reverse) return null;
  const goal = reverse ? from : to;
  const frames = tracks.get(goal);
  if (!frames) return null;
  const knots = [end(0, POZY.A), ...frames, end(1, goal)];
  const times = knots.map((frame) => frame.t);
  const field = (select) => curve(knots.map(select), times);
  const vec = (name, n) => Array.from({length: n}, (_, i) => field((k) => k[name][i]));
  const rotation = vec('rotation', 3);
  const thumb = vec('thumb', 4);
  const spread = vec('spread', 4);
  const digits = Array.from({length: 4}, (_, i) =>
    Array.from({length: 3}, (_, j) => field((k) => k.digits[i][j])));
  const bend = field((k) => k.bend);
  const lift = field((k) => k.lift);
  return (progress) => {
    const t = Math.min(1, Math.max(0, reverse ? 1 - progress : progress));
    const i = Math.max(0, times.slice(0, -1).findLastIndex((k) => k <= t));
    const run = (list) => list.map((entry) => entry(i, t));
    return {rotation: run(rotation), thumb: run(thumb), spread: run(spread),
      digits: digits.map(run), bend: bend(i, t), lift: lift(i, t)};
  };
}
