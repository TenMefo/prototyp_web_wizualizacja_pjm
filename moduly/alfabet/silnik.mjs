import * as THREE from './vendor/three.module.min.js';
import {OutlineEffect} from './vendor/OutlineEffect.js';
import {authoredTrack} from './choreografia.mjs';
import {makeGeminiHand} from './model-dloni.mjs';

const RAD = Math.PI / 180;
const ease = (x) => {
  const t = Math.min(1, Math.max(0, x));
  return t ** 3 * (10 + t * (-15 + 6 * t));
};
const blend = (a, b, t) => a + (b - a) * t;
const vector = (p) => new THREE.Vector3(...p);
const turn = ([x, y, z]) => new THREE.Quaternion().setFromEuler(new THREE.Euler(x * RAD, y * RAD, z * RAD, 'ZYX'));
function handTransition(from, to) {
  // W domyślnym rzucie z przodu oś dłoni jest pionowa także dla N/M.
  // Pełna orientacja znaku pozostaje w wrist i jest dostępna pod kątem/z boku.
  const frontWristAt = pitch => turn([pitch, 0, 0]);
  const track = authoredTrack(from, to);
  if (track) return (progress) => {
    const {rotation, bend, ...frame} = track(progress);
    return {...frame, wrist: turn(rotation), frontWrist: frontWristAt(rotation[0]), bend: bend * RAD};
  };
  const start = turn(from.rotation);
  const finish = turn(to.rotation);
  const fixed = from === to;
  const fingerExcursion = from.digits.reduce((sum, finger, index) =>
    sum + Math.abs(finger[0] - to.digits[index][0]) + Math.abs(finger[1] - to.digits[index][1]), 0);
  const clearance = Math.min(13, fingerExcursion / 21);
  return (t) => {
    const progress = ease(t);
    const wrist = start.clone().slerp(finish, progress);
    const frontWrist = frontWristAt(blend(from.rotation[0], to.rotation[0], progress));
    const thumbTravel = ease((t - 0.03) / 0.91);
    const thumb = from.thumb.map((v, i) => blend(v, to.thumb[i], thumbTravel));
    // Krótki odwód kciuka zostawia miejsce palcom zamykającym się przy dłoni.
    thumb[3] -= clearance * Math.sin(Math.PI * t) ** 2;
    const digits = from.digits.map((finger, index) => {
      const opens = finger[0] + finger[1] > to.digits[index][0] + to.digits[index][1];
      return finger.map((v, joint) => {
        const wave = index * 0.024 + (opens ? (2 - joint) * 0.044 : joint * 0.047);
        const travel = ease((t - 0.045 - wave) / 0.75);
        return blend(v, to.digits[index][joint], travel);
      });
    });
    return {
      wrist, frontWrist, thumb, digits,
      lift: fixed ? 0 : 0.42 * Math.sin(Math.PI * t) ** 2,
      bend: fixed ? 0 : 6 * RAD * Math.sin(Math.PI * t) ** 2,
      spread: from.spread.map((v, i) => blend(v, to.spread[i], progress)),
    };
  };
}

const OFFSCREEN = [12, -28, -2];
const ORIGIN = [0, 0, 0];
const PALM_ANCHOR_HEIGHT = 2.4;
const FRAME_CENTER_HEIGHT = 4.8;

export function makeTransition(from, to) {
  const primary = handTransition(from, to);
  const start = from.support;
  const end = to.support;
  const secondary = start || end ? handTransition(start ?? end, end ?? start) : null;
  return (t) => {
    const progress = ease(t);
    const frame = primary(t);
    frame.offset = (from.offset ?? ORIGIN).map((n, i) => blend(n, (to.offset ?? ORIGIN)[i], progress));
    // Odsunięcie bazowej pozy nie obejmuje ścieżki ruchu samego znaku.
    frame.focusOffset = [...frame.offset];
    frame.twoHands = blend(Number(Boolean(start)), Number(Boolean(end)), progress);
    if (secondary && frame.twoHands > 0) {
      frame.support = secondary(t);
      frame.support.offset = (start?.offset ?? OFFSCREEN).map((n, i) => blend(n, (end?.offset ?? OFFSCREEN)[i], progress));
    }
    return frame;
  };
}

export function createStage(data) {
  const renderer = new THREE.WebGLRenderer({alpha: true, antialias: true});
  renderer.setSize(670, 670);
  renderer.setClearColor(0, 0);
  const edge = new OutlineEffect(renderer);
  edge.autoClear = true;
  const scene = new THREE.Scene();
  const skin = new THREE.MeshPhysicalMaterial({color: '#efb995', roughness: .78, sheen: .17, sheenColor: '#ffdfc8'});
  skin.userData.outlineParameters = {thickness: .0037, color: [.082, .031, .023]};
  const nail = new THREE.MeshPhysicalMaterial({color: '#f6c4a7', roughness: .60, clearcoat: .12});
  nail.userData.outlineParameters = {visible: false};
  const materials = {skin, nail};
  const rig = makeGeminiHand(data, materials);
  const other = makeGeminiHand(data, materials);
  const reflection = new THREE.Group();
  reflection.scale.x = -1;
  reflection.add(other.mesh);
  const hands = new THREE.Group();
  hands.add(rig.mesh, reflection);
  scene.add(hands);
  scene.add(new THREE.HemisphereLight('#fff2e7', '#d6a993', 1.9));
  const key = new THREE.DirectionalLight('#fff9f0', 2.1);
  key.position.set(-7, 10, 13);
  const fill = new THREE.DirectionalLight('#fff6ec', .68);
  fill.position.set(8, 3, 14);
  scene.add(key, fill);
  const camera = new THREE.OrthographicCamera(-12.9, 12.9, 12.9, -12.9, 0.1, 120);
  const focus = new THREE.Vector3();
  const orientation = new THREE.Vector3();
  const anchor = new THREE.Vector3();
  const inverseWrist = new THREE.Quaternion();
  const centerTwoHands = new THREE.Vector3(0, 2, 0);
  function draw(canvas, frame, degrees = 0) {
    const yaw = degrees * RAD;
    const wrist = degrees === 0 ? frame.frontWrist : frame.wrist;
    // Obróć obie dłonie razem wokół nasady głównej, żeby zachować ich kontakt.
    hands.quaternion.copy(wrist).multiply(inverseWrist.copy(frame.wrist).invert());
    anchor.fromArray(frame.offset);
    anchor.y += frame.lift;
    hands.position.copy(anchor).applyQuaternion(hands.quaternion).negate().add(anchor);
    // Trzymaj nasadę dłoni w tym samym punkcie kadru podczas obrotu.
    orientation.set(0, PALM_ANCHOR_HEIGHT, 0).applyQuaternion(wrist);
    const factor = frame.twoHands;
    focus.copy(orientation);
    focus.y += FRAME_CENTER_HEIGHT - PALM_ANCHOR_HEIGHT + frame.lift;
    focus.add(vector(frame.focusOffset));
    focus.lerp(centerTwoHands, factor);
    // Stały zapas miejsca na wyprostowane palce w pozycjach poziomych.
    camera.zoom = blend(.85, .70, factor);
    camera.updateProjectionMatrix();
    camera.position.set(43 * Math.sin(yaw), 1.7, 43 * Math.cos(yaw)).add(focus);
    camera.lookAt(focus);
    rig.paint(frame);
    reflection.visible = Boolean(frame.support);
    if (frame.support) other.paint(frame.support);
    edge.render(scene, camera);
    const context = canvas.getContext('2d');
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.drawImage(renderer.domElement, 0, 0, canvas.width, canvas.height);
  }
  return {draw};
}
