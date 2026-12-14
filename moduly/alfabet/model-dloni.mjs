import * as THREE from './vendor/three.module.min.js';

const RAD = Math.PI / 180;
const X = new THREE.Vector3(1, 0, 0);
const Z = new THREE.Vector3(0, 0, 1);
const NAMES = ['Index', 'Middle', 'Ring', 'Little', 'Thumb'];
const SPECS = [[.25, .085, .88], [.265, .085, .88], [.25, .085, .88], [.22, .085, .88], [.28, .08, .90]];
const SIDES = 24;
const ARC = 8;
const MIX = 3.15;
const v = (a) => new THREE.Vector3(...a);
const ax = (dir) => new THREE.Vector3(dir.y, -dir.x, 0).normalize();

function surface(rows, material) {
  const geometry = new THREE.BufferGeometry();
  const coords = new THREE.Float32BufferAttribute(new Float32Array(rows * SIDES * 3), 3);
  const indices = [];
  for (let row = 0; row < rows - 1; row++) {
    for (let i = 0; i < SIDES; i++) {
      const a = row * SIDES + i;
      const b = row * SIDES + (i + 1) % SIDES;
      indices.push(a, a + SIDES, b, b, a + SIDES, b + SIDES);
    }
  }
  geometry.setIndex(indices);
  geometry.setAttribute('position', coords);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.frustumCulled = false;
  return {
    mesh,
    write(getPoint) {
      for (let row = 0; row < rows; row++) {
        for (let i = 0; i < SIDES; i++) {
          const point = getPoint(row, 2 * Math.PI * i / SIDES);
          coords.setXYZ(row * SIDES + i, point.x, point.y, point.z);
        }
      }
      coords.needsUpdate = true;
      geometry.computeVertexNormals();
    },
  };
}

function palmSurface(material) {
  // Śródręcze, kłąb kciuka i nadgarstek połączone w jeden przekrój.
  // Y, środek X, półszerokość, półgłębokość, środek Z, łuk kostek.
  const crossSections = [
    [-6,-.32,.025,.02,.01,0], [-6,-.32,2.58,1.43,.01,0],
    [-5.8,-.31,2.68,1.50,.01,0], [-4.7,-.28,2.64,1.53,.03,0],
    [-2.7,-.23,2.48,1.47,.05,0], [-.8,-.12,2.37,1.40,.08,0],
    [.8,.02,2.49,1.51,.12,0], [2.4,.04,2.94,1.54,.14,0],
    [4.05,-.08,3.25,1.51,.06,0], [5.35,-.29,3.51,1.41,-.07,0],
    [6.33,-.32,3.52,1.21,-.18,-.05], [7.02,-.27,3.35,.91,-.29,-.23],
    [7.34,-.23,3.03,.50,-.47,-.30], [7.44,-.21,.025,.02,-.50,0],
  ];
  const steps = 3;
  const rows = [crossSections[0], crossSections[1]];
  for (let row = 1; row < crossSections.length - 1; row++) {
    const a = crossSections[Math.max(1, row - 1)], b = crossSections[row];
    const c = crossSections[row + 1], d = crossSections[Math.min(row + 2, crossSections.length - 1)];
    for (let j = 1; j <= steps; j++) {
      const t = j / steps;
      rows.push(b.map((value, i) => {
        if (i === 0) return THREE.MathUtils.lerp(value,c[i],t);
        return value + .5 * t * (c[i]-a[i] + t * (2*a[i]-5*value+4*c[i]-d[i] + t * (3*value-3*c[i]+d[i]-a[i])));
      }));
    }
  }
  const body = surface(rows.length, material);
  const point = new THREE.Vector3();
  const skin = rows.map(([y, x, width, depth, z, arch]) => Array.from({length: SIDES}, (_, col) => {
    const angle = 2 * Math.PI * col / SIDES;
    const c = Math.cos(angle), s = Math.sin(angle);
    const profile = Math.sign(c) * Math.abs(c) ** .78;
    const mound = Math.max(0, s) * (.57 * Math.exp(-((y - 2.65) ** 2) / 2.9) * Math.max(0, c) ** 1.25
      + .22 * Math.exp(-((y - 4.1) ** 2) / 4) * Math.max(0, -c));
    return [x + Math.max(.02, width) * profile, y + arch * c * c, z + Math.max(.02, depth) * s + mound];
  }));
  return {
    mesh: body.mesh,
    paint(bend) {
      body.write((row, angle) => {
        const p = skin[row][Math.round(angle * SIDES / (2 * Math.PI)) % SIDES];
        const weight = THREE.MathUtils.smoothstep(p[1], -2.3, 1.9);
        return point.fromArray(p).applyAxisAngle(X, bend * weight);
      });
    },
  };
}

function digit(name, index, rest, skin, nailMaterial) {
  const [baseRadius, taper, flatten] = SPECS[index];
  const r = baseRadius * MIX;
  const points = [1, 2, 3].map((i) => rest.bones.get(name + i));
  points.push(rest.tips.get(name));
  const links = points.slice(1).map((point, i) => point.clone().sub(points[i]));
  const axes = links.map(ax);
  const radii = links.map((_, i) => r * (1 - i * taper));
  const thumb = name === 'Thumb';
  const profile = surface(2 * ARC + 9 + Number(thumb), skin);

  // Zaokrąglony, wypukły paznokieć po grzbietowej stronie palca.
  const nail = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 14), nailMaterial);
  const tipLength = links[2].length();
  nail.scale.set(radii[2] * .60, tipLength * .24, .105);
  const nailBasis = new THREE.Matrix4();
  const nailFrame = new THREE.Quaternion();
  const joint = new THREE.Quaternion();
  const spread = new THREE.Quaternion();
  const q = new THREE.Quaternion();
  const pos = new THREE.Vector3();
  const ringPoint = new THREE.Vector3();
  const side = new THREE.Vector3();
  const back = new THREE.Vector3();
  const aim = new THREE.Vector3();

  return {
    nodes: [profile.mesh, nail],
    paint(angles, swing, bend) {
      q.setFromAxisAngle(X, bend);
      const chain = [points[0].clone().applyQuaternion(q)];
      let radial;
      for (let i = 0; i < 3; i++) {
        joint.setFromAxisAngle(axes[i], angles[i] * RAD);
        if (!i) joint.premultiply(spread.setFromAxisAngle(Z, swing * RAD));
        q.multiply(joint);
        if (!i) radial = axes[0].clone().applyQuaternion(q);
        chain.push(chain[i].clone().add(links[i].clone().applyQuaternion(q)));
      }
      // Oś palca biegnie przez stawy o stałych odległościach. Zaokrąglamy
      // tylko okolice zgięcia, żeby skóra nie załamywała się
      const dirs = chain.slice(1).map((p, i) => p.clone().sub(chain[i]).normalize());
      const frames = [];
      const push = (p, radius) => frames.push([p, radius]);
      const base = chain[0].clone().addScaledVector(dirs[0], -r * .55);
      push(base, .02);
      push(base.clone().addScaledVector(dirs[0], r * .18), r * (thumb ? .51 : .80));
      push(chain[0].clone(), r * (thumb ? .87 : 1));
      if (thumb) {
        push(chain[0].clone().lerp(chain[1], .30), r * 1.27);
      }
      for (let i = 1; i < 3; i++) {
        const joint = chain[i];
        const before = dirs[i - 1], after = dirs[i];
        const radius = (radii[i - 1] + radii[i]) / 2;
        const half = before.angleTo(after) / 2;
        const reach = Math.min(links[i - 1].length() * .39, links[i].length() * .39,
          radius * (.18 + Math.tan(half) * 1.16));
        const start = joint.clone().addScaledVector(before, -reach);
        const finish = joint.clone().addScaledVector(after, reach);
        for (let k = 0; k <= ARC; k++) {
          const t = k / ARC;
          const p = start.clone().multiplyScalar((1-t)**2).addScaledVector(joint, 2*t*(1-t)).addScaledVector(finish,t*t);
          push(p, radius * (1 - .09 * Math.sin(Math.PI * t) * Math.sin(half)));
        }
      }
      const end = chain[3], along = dirs[2], last = radii[2];
      const cap = Math.min(last, tipLength * .42);
      for (const alpha of [0, Math.PI / 6, Math.PI / 3, Math.PI / 2]) {
        push(end.clone().addScaledVector(along, -cap * (1 - Math.sin(alpha))), Math.max(.015, last * Math.cos(alpha)));
      }
      // Ramka przekroju podąża za osią zgięcia. Kolejne pierścienie nie
      // obracają się wokół własnej osi po obrocie nadgarstka
      const bases = frames.map(([center], i) => {
        const tangent = frames[Math.min(i+1, frames.length-1)][0].clone().sub(frames[Math.max(0,i-1)][0]).normalize();
        const x = radial.clone().addScaledVector(tangent, -radial.dot(tangent)).normalize();
        return {x, z: x.clone().cross(tangent).normalize()};
      });
      profile.write((row, theta) => {
        const [center, radius] = frames[row];
        const {x, z} = bases[row];
        return ringPoint.copy(center).addScaledVector(x, Math.cos(theta) * radius)
          .addScaledVector(z, Math.sin(theta) * radius * flatten);
      });

      aim.copy(along);
      side.copy(axes[2]).applyQuaternion(q);
      back.crossVectors(side, aim).normalize();
      nailBasis.makeBasis(side, aim, back);
      nailFrame.setFromRotationMatrix(nailBasis);
      nail.quaternion.copy(nailFrame);
      pos.copy(chain[2]).addScaledVector(along, tipLength * .60).addScaledVector(back, -last * flatten * .91);
      nail.position.copy(pos);
    },
  };
}

export function makeGeminiHand(data, materials) {
  const mesh = new THREE.Group();
  const rest = {
    bones: new Map(data.bones.map(({name, pos}) => [name, v(pos)])),
    tips: new Map(Object.entries(data.tips).map(([name, pos]) => [name, v(pos)])),
  };
  const palm = palmSurface(materials.skin);
  const fingers = NAMES.map((name, i) => digit(name, i, rest, materials.skin, materials.nail));
  mesh.add(palm.mesh, ...fingers.flatMap((finger) => finger.nodes));

  return {
    mesh,
    paint(frame) {
      mesh.quaternion.copy(frame.wrist);
      mesh.position.fromArray(frame.offset ?? [0, 0, 0]);
      mesh.position.y += frame.lift;
      palm.paint(frame.bend);
      frame.digits.forEach((angles, i) => fingers[i].paint(angles, frame.spread[i], frame.bend));
      fingers[4].paint(frame.thumb, frame.thumb[3], frame.bend);
    },
  };
}

/** The same forward-kinematics directions used by digit.paint, exported so
 * the full-body avatar can reuse the authored alphabet without duplicating poses. */
export function fingerDirections(data,frame){
  const rest=new Map(data.bones.map(({name,pos})=>[name,v(pos)])),result={};
  for(const [index,name] of NAMES.entries()){
    const points=[1,2,3].map(i=>rest.get(name+i));points.push(v(data.tips[name]));
    const links=points.slice(1).map((point,i)=>point.clone().sub(points[i]));
    const angles=index===4?frame.thumb:frame.digits[index];
    const swing=index===4?frame.thumb[3]:frame.spread[index];
    const rotation=new THREE.Quaternion().setFromAxisAngle(X,frame.bend);
    for(let i=0;i<3;i++){
      const turn=new THREE.Quaternion().setFromAxisAngle(ax(links[i]),angles[i]*RAD);
      if(i===0)turn.premultiply(new THREE.Quaternion().setFromAxisAngle(Z,swing*RAD));
      rotation.multiply(turn);
      result[name.toLowerCase()+(i+1)]=links[i].clone().applyQuaternion(rotation).normalize().toArray();
    }
  }
  return result;
}
