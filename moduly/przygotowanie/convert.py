"""Convert ordered still images of one gesture into the shared animation format."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unicodedata
import re
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
RIG = json.loads((ROOT / "moduly/szkielet/wspolne/szkielet.json").read_text(encoding="utf-8"))


def unit(vector):
    length = math.hypot(*vector)
    return [float(v) / length for v in vector] if math.isfinite(length) and length > 1e-8 else None


def identifier(word):
    ascii_word = unicodedata.normalize("NFKD", word.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
    slug = re.sub("[^a-z0-9]+", "-", ascii_word).strip("-")[:60].rstrip("-")
    return f"{slug or 'gest'}-{uuid4().hex[:8]}"


def validate_word(word):
    if not any(c.isalnum() for c in word) or len(word) > 120:
        raise ValueError("Wpisz nazwę słowa lub zwrotu (maks. 120 znaków).")


def validate_input(word, entries):
    validate_word(word)
    if not 1 <= len(entries) <= 1000:
        raise ValueError("Wybierz od 1 do 1000 stopklatek.")
    times = [t for _, t in entries]
    if times[0] != 0 or any(not math.isfinite(t) or t < 0 or t > 120 for t in times) or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("Czasy muszą rosnąć, od 0 do maksymalnie 120 s.")
    for path, _ in entries:
        if not Path(path).is_file():
            raise ValueError(f"Brak obrazu: {Path(path).name}")


def neutral():
    directions = {name: unit(rest) for name, _, rest, _ in RIG["body"]}
    for side, sign in (("L", 1), ("R", -1)):
        directions.update({name + side: unit([rest[0] * sign, *rest[1:]]) for name, _, rest, _ in RIG["paired"]})
        for finger, base, lengths, _ in RIG["fingers"]:
            for index in range(len(lengths)):
                v = [-.65 * sign, .68, .34] if finger == "thumb" else [base[0] * 1.3, .99, .1 + index * .13]
                directions[f"{finger}{index+1}{side}"] = unit(v)
    return dict(root=[0, .925, 0], directions=directions, rotations=dict(head=[0,0,0,1], handL=[1,0,0,0], handR=[1,0,0,0]),
                face=dict.fromkeys(RIG["face"], 0))


def quat_from_matrix(matrix):
    """Rotation matrix -> [x,y,z,w] using its largest diagonal component."""
    trace = sum(matrix[i][i] for i in range(3))
    if trace > 0:
        s = 2 * math.sqrt(1 + trace)
        return unit([(matrix[2][1]-matrix[1][2])/s, (matrix[0][2]-matrix[2][0])/s, (matrix[1][0]-matrix[0][1])/s, s/4])
    i = max(range(3), key=lambda k: matrix[k][k])
    j, k = (i+1) % 3, (i+2) % 3
    s = 2 * math.sqrt(1+matrix[i][i]-matrix[j][j]-matrix[k][k])
    q = [0.] * 4
    q[i], q[j], q[k], q[3] = s/4, (matrix[j][i]+matrix[i][j])/s, (matrix[k][i]+matrix[i][k])/s, (matrix[k][j]-matrix[j][k])/s
    return unit(q)


def assign_hands(pose, hands):
    """Find a one-to-one assignment near body wrists. Leave ambiguous matches missing."""
    from itertools import product
    if len(pose) != 33:
        return {}
    options = {}
    for side, index in (("L", 15), ("R", 16)):
        wrist = pose[index]
        possible = [(None, .17)]
        if (wrist.visibility or 0) >= .3:
            for i, hand in enumerate(hands):
                distance = math.hypot(wrist.x-hand[0].x, wrist.y-hand[0].y)
                if distance < .16:
                    possible.append((i, distance))
        options[side] = possible
    candidates = ((a[1]+b[1],a[0],b[0]) for a,b in product(options["L"],options["R"])
                  if a[0] is None or b[0] is None or a[0]!=b[0])
    ranked = sorted(candidates,key=lambda v:v[0])
    score, *best = ranked[0]
    close = [row for row in ranked if row[0]-score < .025]
    return {side: index for column,(side,index) in enumerate(zip(("L","R"),best),1)
            if index is not None and all(row[column]==index for row in close)}


class Detector:
    def __init__(self, stack, video=False):
        import numpy as np
        import mediapipe as mp
        from mediapipe.tasks.python import vision
        self.np, self.mp = np, mp
        self.video = video
        def options(kind):
            path = Path(__file__).parent / "model" / f"{kind}_landmarker.task"
            if not path.is_file():
                raise ValueError(f"Brak modelu MediaPipe: {path.name}")
            mode = vision.RunningMode.VIDEO if video else vision.RunningMode.IMAGE
            return dict(base_options=mp.tasks.BaseOptions(model_asset_path=str(path)), running_mode=mode)
        self.pose = stack.enter_context(vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(**options("pose"))))
        self.hand = stack.enter_context(vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(**options("hand"),num_hands=2)))
        self.face = stack.enter_context(vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            **options("face"),output_face_blendshapes=True,output_facial_transformation_matrixes=True)))

    def measure(self,path,mirror=False):
        from PIL import Image, ImageOps
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            if mirror:
                image = ImageOps.mirror(image)
            image.thumbnail((1600,1600))
            return self.measure_rgb(image)

    def measure_rgb(self, image, timestamp_ms=None):
        np = self.np
        data = self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=np.ascontiguousarray(image))
        tasks = (self.pose, self.hand, self.face)
        if self.video:
            pose, hands, face = [task.detect_for_video(data, timestamp_ms) for task in tasks]
        else:
            pose, hands, face = [task.detect(data) for task in tasks]
        directions, rotations, expression = {}, {}, {}
        quality = dict(pose="missing",handL="missing",handR="missing",face="missing")
        observation = {}
        if pose.pose_world_landmarks:
            tracked = pose.pose_world_landmarks[0]
            normalized = pose.pose_landmarks[0]
            observation = {
                "aspect": float(data.width / data.height),
                "pose": [[float(p.x),float(p.y),float(p.z),float(p.visibility or 0)] for p in normalized],
                "world": [[float(p.x),-float(p.y),-float(p.z),float(p.visibility or 0)] for p in tracked],
                "hands": {}
            }
            raw = [np.array([p.x,-p.y,-p.z]) if (p.visibility or 0) >= .5 and (p.presence is None or p.presence >= .5)
                   else None for p in tracked]

            def midpoint(*ids):
                return np.mean([raw[i] for i in ids],axis=0) if all(raw[i] is not None for i in ids) else None

            pelvis, chest, head = midpoint(23,24), midpoint(11,12), midpoint(7,8)
            torso = pelvis if pelvis is not None else (chest - [0,.45,0] if chest is not None else None)
            backbone = (chest-torso) if torso is not None and chest is not None else None
            if backbone is not None and (direction:=unit(backbone)) is not None:
                directions["spine"] = directions["chest"] = direction
                quality["pose"] = "measured" if pelvis is not None else "partial"
            neck = chest + [0,.10,0] if chest is not None else None
            pairs = {"head": (neck,head)}
            for side,ids in (("L",(11,13,15,23,25,27,29,31)),("R",(12,14,16,24,26,28,30,32))):
                shoulder,elbow,wrist,hip,knee,ankle,heel,toe = (raw[i] for i in ids)
                for name,pair in {"shoulder":(chest,shoulder),"elbow":(shoulder,elbow),"wrist":(elbow,wrist),
                                  "hip":(pelvis,hip),"knee":(hip,knee),"ankle":(knee,ankle),"heel":(ankle,heel),"toe":(ankle,toe)}.items():
                    pairs[name+side] = pair
            for key,(a,b) in pairs.items():
                if a is not None and b is not None and (direction:=unit(b-a)) is not None:
                    directions[key] = direction
            needed = {name+side for name, *_ in RIG["paired"] for side in ("L","R")}
            if quality["pose"] == "measured" and not needed.issubset(directions):
                quality["pose"] = "partial"

            for side,i in assign_hands(pose.pose_landmarks[0],hands.hand_landmarks).items():
                hand = np.array([[p.x,-p.y,-p.z] for p in hands.hand_world_landmarks[i]])
                sign = 1 if side == "L" else -1
                y = unit(hand[9]-hand[0])
                if y is None:
                    continue
                z = unit(np.cross((hand[17]-hand[5])*sign,y))
                if z is None:
                    continue
                x = unit(np.cross(y,z))
                basis = np.column_stack((x,y,z))
                finger_directions={}
                for (finger,*_),start in zip(RIG["fingers"],(1,5,9,13,17)):
                    for j in range(3):
                        v = unit(basis.T @ (hand[start+j+1]-hand[start+j]))
                        if v is not None:
                            finger_directions[f"{finger}{j+1}{side}"] = v
                if len(finger_directions)==15:
                    directions.update(finger_directions)
                    rotations["hand"+side] = quat_from_matrix(basis)
                    quality["hand"+side] = "measured"
                    observation["hands"][side] = [[float(p.x),float(p.y),float(p.z)] for p in hands.hand_landmarks[i]]

        if face.face_blendshapes:
            expression = {c.category_name:max(0.,min(1.,float(c.score))) for c in face.face_blendshapes[0]}
        if len(face.facial_transformation_matrixes):
            m = np.asarray(face.facial_transformation_matrixes[0])[:3,:3]
            u,_,v = np.linalg.svd(m)
            basis = u @ v
            if np.linalg.det(basis)<0:
                u[:,-1]*=-1
                basis=u@v
            rotations["head"] = quat_from_matrix(basis)
        if expression or "head" in rotations:
            quality["face"] = "measured" if expression and "head" in rotations else "partial"
        return dict(directions=directions,rotations=rotations,face=expression,quality=quality,observation=observation)


def rest_frame(t):
    return dict(t=t, boundary="arms-down", **neutral())


def rest_boundaries(frames):
    ramp = RIG["restTransitionSeconds"]
    factor = min(1., (120-2*ramp)/frames[-1]["t"]) if frames[-1]["t"] else 1.
    shifted = [dict(frame,t=ramp+frame["t"]*factor) for frame in frames]
    return [rest_frame(0), *shifted, rest_frame(min(120,shifted[-1]["t"]+ramp))]


def assemble(word, entries, measurements, mirror=False, source_type="local-stills"):
    if not any(frame["quality"]["pose"] in ("measured","partial") for frame in measurements):
        raise ValueError("Nie wykryto sylwetki. Upewnij się, że w ujęciu widać co najmniej barki.")
    default = neutral()
    frames = []
    channels = {}
    for field in ("directions","rotations","face"):
        keys = set(default[field]).union(*(m[field] for m in measurements))
        channels[field] = {key:[(j,m[field][key]) for j,m in enumerate(measurements) if key in m[field]] for key in sorted(keys)}
    for (path,t),measurement in zip(entries,measurements):
        frame = dict(t=t,root=default["root"].copy(),quality=measurement["quality"].copy(),
                     unmeasuredBones=sorted(set(default["directions"])-set(measurement["directions"])))
        if path is not None:
            frame["image"] = Path(path).name
        for field in channels:
            values = {}
            for key,observations in channels[field].items():
                base = default[field].get(key,0)
                # Reuse a nearby posture only as an estimate; distant gaps keep the neutral pose.
                if key in measurement[field]:
                    value = measurement[field][key]
                else:
                    nearby = min(observations,key=lambda item:abs(entries[item[0]][1]-t),default=None)
                    value = nearby[1] if nearby is not None and abs(entries[nearby[0]][1]-t)<=.35 and field!="face" else base
                values[key] = deepcopy(value)
            frame[field] = values
        frames.append(frame)
    from motion import prepare_motion
    frames, audit = prepare_motion(frames, measurements)
    return dict(schema="migaj-keyframes",version=1,rig=RIG["id"],id=identifier(word),word=word,review="draft",
                source=dict(type=source_type,mirroredInput=mirror,depth="estimated-from-single-camera"),
                frames=rest_boundaries(frames),motionQuality=audit,processing="fixed-rig-front-contact-v2")


def convert(word, entries, output, mirror=False, progress=lambda *_:None):
    validate_input(word,entries)
    with ExitStack() as stack:
        detector=Detector(stack)
        measurements=[]
        for i,(path,_) in enumerate(entries,1):
            try:
                measurements.append(detector.measure(path,mirror))
            except OSError as exc:
                raise ValueError(f"Nie można odczytać obrazu {Path(path).name}.") from exc
            progress(i,len(entries))
    clip=assemble(word,entries,measurements,mirror)
    write_clip(clip,output)
    return clip


def write_clip(clip,output):
    output=Path(output)
    if output.suffix.lower()!=".json":
        raise ValueError("Wynik musi mieć rozszerzenie .json.")
    with tempfile.NamedTemporaryFile(mode="w",dir=output.parent,encoding="utf-8",delete=False) as handle:
        temp=Path(handle.name)
        try:
            json.dump(clip,handle,ensure_ascii=False,allow_nan=False,indent=2)
            handle.close()
            temp.replace(output)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--word",required=True)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--step",type=float,default=.20,help="Seconds between stills.")
    parser.add_argument("--mirror",action="store_true")
    parser.add_argument("images",nargs="+",type=Path)
    args=parser.parse_args()
    if not math.isfinite(args.step) or args.step<=0:
        parser.error("--step must be positive")
    try:
        clip=convert(args.word.strip(),[(path,i*args.step) for i,path in enumerate(args.images)],args.output,args.mirror,
                     lambda i,n:print(f"Klatka {i}/{n}",flush=True))
    except (ValueError,RuntimeError,ImportError,OSError) as exc:
        parser.exit(1,f"{exc}\n")
    print(f"Zapisano {len(clip['frames'])} klatek do {args.output}")


if __name__=="__main__":
    main()
