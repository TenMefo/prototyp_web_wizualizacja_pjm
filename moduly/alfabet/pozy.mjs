const loose = [4, 6, 4];
const fist = [75, 88, 62];
const hook = [19, 82, 48];
const restThumb = [18, 25, 10, 20];

function pose(rotation, thumb, digits, spread = [0, 0, 0, 0]) {
  return {rotation, thumb, digits, spread};
}

// Te znaki wymagają skośnego albo poziomego ułożenia dłoni.
const inclined = (shape) => ({...shape, keepFrontTilt: true});

// Kolejność palców: wskazujący, środkowy, serdeczny, mały.
// Kąty paliczków zapisane w stopniach względem poprzedniego stawu.
// Kciuk biegnie wzdłuż promieniowej krawędzi i pozostaje za kostką wskazującego.
const A = pose([8, -20, -9], [-14, 9, 7, 29], [fist, fist, fist, [77, 93, 64]]);
const B = pose([3, 10, 4], [24, 27, 13, 31], [loose, loose, loose, loose], [5, 2, -2, -6]);
const C = pose([8, -34, -8], [12, 19, 27, -5], [hook, fist, fist, fist], [-4, 0, 0, 0]);
const CZ = pose([2, -23, -8], [18, 39, 26, 13], [hook, hook, fist, fist], [-2, 7, 0, 0]);
const E = inclined(pose([-9, -25, -43], [34, 18, 18, 51], [[53, 17, 8], [56, 21, 9], [62, 24, 11], [68, 28, 13]]));
const F = pose([0, -26, -4], [21.2, 15.7, 14, 37.4], [[40.6, 46.3, 31.8], loose, loose, loose], [2.4, 8, 16, 28]);
const I = pose([5, -12, 3], [39, 15, 14, 62], [fist, fist, fist, loose], [0, 0, 0, 15]);
const L = pose([3, -8, -6], [1, 4, 3, -20], [loose, fist, fist, fist], [-4, 0, 0, 0]);
const M = inclined(pose([1, 160, -86], [0, 8, 8, 11], [loose, loose, loose, [59, 82, 48]], [5, 2, -2, 0]));
const N = {...M, digits: [loose, loose, fist, fist], spread: [5, 1, 0, 0]};
const O = pose([4, -35, -15], [21.2, 15.7, 14, 37.4], [[40.6, 46.3, 31.8], [4, 10, 7], loose, loose], [2.4, 9, 20, 31]);
const R = pose([5, -7, 1], [39, 23, 9, 56], [[7, 5, 5], [1, 8, 2], fist, fist], [21, -10, 0, 0]);
const S = pose([4, -24, -7], [8, 10, 5, -9], [[34, 56, 37], loose, loose, loose], [0, 10, 23, 29]);
const Z = pose([6, -3, 1], [39, 23, 9, 56], [loose, fist, fist, fist], [4, 0, 0, 0]);
const X = pose([5, -22, -49], [34, 24, 10, 47], [loose, fist, fist, fist], [4, 0, 0, 0]);

export const POZY = Object.freeze({
  A, Ą: A, B, C, Ć: C, CH: CZ, CZ,
  D: pose([-12, 70, -12], [30, 22, 15, 51], [loose, fist, fist, fist]),
  E, Ę: E, F,
  G: pose([6, -27, -4], [22.1, 12.8, 14, 36], [[39.6, 47.4, 31.8], loose, loose, loose], [-5.8, 8, 18, 30]),
  H: pose([6, -13, -8], [37, 19, 12, 57], [hook, hook, fist, fist], [-8, 7, 0, 0]),
  I, J: I,
  K: pose([4, -12, -4], [2, 9, 7, -4], [loose, loose, fist, fist], [-2, 8, 0, 0]),
  L, Ł: L, M, N, Ń: N, O, Ó: O,
  P: inclined(pose([-8, -37, -39], [33, 23, 11, 50], [[41, 8, 9], [52, 54, 34], fist, fist])),
  Q: {...O, offset: [5, -1, 0], support: {...pose([4, 10, 76], [28, 20, 15, 48], [loose, fist, fist, fist]), offset: [10.5, -8, -1.5]}},
  R, RZ: R, S, Ś: S,
  SZ: pose([2, 82, 3], B.thumb, B.digits, B.spread),
  T: pose([5, -15, -8], [16, 12, 13, 20], [[29, 57, 28], loose, loose, loose], [-4, 9, 20, 29]),
  U: inclined(pose([33, 161, -115], [38, 17, 12, 47], [[23, 8, 4], [26, 9, 5], fist, fist], [-5, 10, 0, 0])),
  V: pose([3, -9, -4], [37, 23, 15, 52], [loose, loose, fist, fist], [-13, 15, 0, 0]),
  W: pose([3, -15, -5], [45, 18, 13, 64], [loose, loose, loose, fist], [-13, 4, 19, 0]),
  X: {...X, offset: [-8, -7, .8], support: {...X, offset: [-8, -7, -.6]}},
  Y: pose([1, -15, 2], restThumb, [loose, fist, fist, loose], [5, 0, 0, 19]),
  Z, Ź: Z, Ż: Z,
});
