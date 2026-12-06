#!/usr/bin/env python3
"""qa.py — continuity QA for an AI-video scene.

Three lanes, cheapest first:

  lint    free, no video: reads the beat prompts and flags self-contradictions
          (leftover props, "hands only" next to "two people only", missing
          geography). A prompt that contradicts itself is a shot that will fail.

  cv      free, local CPU: intra-take frame jumps, character re-ID (InsightFace)
          to find a duplicated or un-cast person, and set-drift outliers by
          colour histogram against the location plate and the other beats.

  vision  cents: one Gemini call per beat. Five frames of the take, the location
          plate and the character plates, plus a fixed physical questionnaire.
          Narrow, reference-bound questions only — a cold "find errors" prompt
          returns clean=true on takes that are visibly broken.

Usage:
    python qa.py --scene "scene 7" --all
    python qa.py --scene "scene 7" --shot s13-wd40 --all
    python qa.py --scene "scene 7" --clip clips/s13-wd40.mp4 --shot s13-wd40 --all
    python qa.py --scene "scene 7" --all --no-vision        # free lanes only
    python qa.py --scene "scene 7" --all --reuse            # rebuild the report from the
                                                            # cached vision-raw.json, no API

Writes qa/faults.json, qa/report.md (grouped by pattern, not one row per beat), evidence
crops in qa/frames/.
Exit code is 0; read the report. It is a review sheet, not a judge.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ----------------------------------------------------------------- constants

PROP_LEFTOVERS = ["the iron"]
FACE_MATCH = 0.34          # cosine floor; calibrated on real takes (the two leads' medians were .62 and .49)
FACE_DET_MIN = 0.65        # buffalo_l det_score floor — below this it is a hand/object
FACE_MARGIN = 0.15         # best minus second-best identity, else the face is ambiguous
SET_OUTLIER_K = 2.5        # MAD multiplier for a set-drift flag
SET_OUTLIER_MIN = 0.22     # never flag below this Bhattacharyya distance

RUBRIC = """You are a script supervisor checking ONE shot of an AI-generated short drama.

Image 1 is the locked location plate for this room.
{refs}
The frames of the shot follow, in time order.

THE INTENDED SHOT — the prompt that generated it:
---
{prompt}
---

Answer only from what is visible in the frames. Be literal and physical. Do not smooth
over an error and do not comment on acting or quality.

1. intended_bodies: from the prompt, how many people should be in frame? A hands-only
   insert is 0.
2. observed_bodies: count DISTINCT BODIES, not arms. For every visible arm or hand, say
   which body it attaches to; an arm that cannot attach to a visible torso goes under
   arms_without_body. AI shots duplicate characters by adding a limb nobody owns.
3. doors: every door leaf and every cased doorway, where it is relative to the main
   person, whether it is open, and whether the prompt intends it to be visible.
4. wardrobe: the garment actually worn, and whether it matches THE PROMPT. Judge against
   the prompt, not the reference image — a later beat may change wardrobe on purpose.
5. set: give this row for Image 1 (plate) and for the shot:
   {{"pattern":"plain|patterned|floral-print","dominant_colour":"...","seat_cushions":N,
     "arm_shape":"rolled|square|track|n/a","throw_pillows":"none|floral|plain|n/a"}}
6. props: what is actually in frame, with repeats counted.

Return JSON only:
{{"intended_bodies":N,"observed_bodies":N,"arms_without_body":N,
 "people":[{{"who":"...","visible":"face|torso|arm|hand"}}],
 "doors":[{{"where":"...","open":true,"intended":true}}],
 "wardrobe":[{{"who":"...","garment":"...","matches_prompt":true}}],
 "set":{{"plate":{{...}},"shot":{{...}}}},
 "props":["..."],
 "faults":[{{"type":"duplicate-person|extra-person|missing-person|door-count|wardrobe|set|prop|blocking",
             "subject":"two or three words naming the thing, e.g. badge, second figure, extra doorway, boots",
             "at_seconds":N,"what":"one sentence describing what is visibly wrong"}}]}}
If nothing is wrong, faults is []. A fault must name something you can see."""

# --------------------------------------------------------------------- utils


def cast_names():
    """Display names from cast.tsv — the QA gate should not know who is in the film."""
    for base in (os.environ.get("AIV_DIR"), os.environ.get("AIV_SERIES")):
        if not base:
            continue
        path = os.path.join(base, "cast.tsv")
        if os.path.exists(path):
            names = []
            with open(path) as fh:
                for line in fh:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = [x.strip() for x in line.split("\t")]
                    if len(parts) >= 2:
                        names.append(parts[1])
            if names:
                return names
    return []


def cast_plates(scene) -> dict[str, tuple[str, Path]]:
    """role -> (display name, plate image).

    `cast.tsv` when the project has one (role, display, plate — the same file
    `aiv-render` and the prompts read), otherwise the two plates this gate was born
    on. Generalised 2026-12-06 so a lane that is not the drama series can use it: the
    music lane has seven people and no sal/mina. A role whose plate is missing is
    skipped rather than guessed.
    """
    out: dict[str, tuple[str, Path]] = {}
    p = scene.root / "cast.tsv"
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [x.strip() for x in line.split("\t")]
            if len(parts) < 3:
                continue
            role, display, plate = parts[0], parts[1] or parts[0], parts[2]
            path = scene.root / plate
            if path.exists():
                out[role] = (display, path)
        if out:
            return out
    for name in ("sal", "mina"):
        path = scene.root / "samples" / f"{name}_flat.jpg"
        if path.exists():
            out[name] = (name.title(), path)
    return out


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def ffprobe_duration(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def grab(src: Path, t: float, out: Path, width: int = 960) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(t, 0):.3f}", "-i", str(src),
         "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(out)])
    return out


# --------------------------------------------------------------------- scene


class Scene:
    def __init__(self, root: Path, clip: Path | None = None, shot: str | None = None):
        self.root = root.resolve()
        self.clip = clip
        self.loc = self._load_loc()
        if clip:
            name = shot or clip.stem
            self.beats = [{"shot": name, "start": 0.0, "length": ffprobe_duration(clip)}]
            self.video = clip
        else:
            self.beats = self._load_beats()
            self.video = self.root / "final.mp4"
        if shot:
            self.beats = [b for b in self.beats if b["shot"] == shot] or self.beats

    def _load_loc(self) -> dict[str, str]:
        p = self.root / "location.tsv"
        if not p.exists():
            return {}
        return dict(line.split("\t") for line in p.read_text().strip().splitlines() if "\t" in line)

    def _load_beats(self) -> list[dict]:
        p = self.root / "beats.tsv"
        if p.exists():
            out = []
            for line in p.read_text().strip().splitlines():
                shot, start, length = line.split("\t")
                out.append({"shot": shot, "start": float(start), "length": float(length)})
            return out
        # music lane: cuts.tsv is (shot, start frame, frames), at build.conf fps
        p = self.root / "cuts.tsv"
        if p.exists():
            fps = 30.0
            conf = self.root / "build.conf"
            if conf.exists():
                for line in conf.read_text().splitlines():
                    if line.startswith("fps="):
                        try:
                            fps = float(line.split("=", 1)[1].split("#")[0].strip())
                        except ValueError:
                            pass
            out = []
            for line in p.read_text().splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                shot, start, frames = line.split("\t")[:3]
                out.append({"shot": shot, "start": int(start) / fps,
                            "length": int(frames) / fps})
            return out
        # fixed-grid scenes: accumulate from shots.txt
        shots = self.root / "shots.txt"
        if not shots.exists():
            raise SystemExit(f"{self.root}: no beats.tsv, cuts.tsv or shots.txt — "
                             f"nothing describes the shots")
        out, t = [], 0.0
        for line in shots.read_text().splitlines():
            m = re.search(r"file '(.*)'", line)
            if not m:
                continue
            d = ffprobe_duration(self.root / m.group(1))
            out.append({"shot": Path(m.group(1)).stem, "start": t, "length": d})
            t += d
        return out

    def prompt(self, shot: str) -> str:
        for lang in ("en",):
            for cand in (f"prompts/{lang}/{shot}.txt", f"prompts/{shot}.txt"):
                p = self.root / cand
                if p.exists():
                    return p.read_text()
        return ""

    def plate(self, shot: str) -> Path | None:
        loc = self.loc.get(shot)
        if not loc:
            return None
        p = self.root / "samples" / f"{loc}.jpg"
        return p if p.exists() else None


# ---------------------------------------------------------------------- lint


def lint(scene: Scene) -> list[dict]:
    out = []
    for b in scene.beats:
        shot = b["shot"]
        text = scene.prompt(shot)
        if not text:
            continue
        low = text.lower()

        for prop in PROP_LEFTOVERS:
            # "the iron" is shorthand for the cast-iron radiator in this script;
            # only a prompt with no radiator in it is actually naming a stray prop.
            if prop in low and "radiator" not in low:
                out.append(dict(shot=shot, lane="lint", severity="high", type="leftover-prop",
                                what=f'prompt still says "{prop}" — a prop that is not in this beat',
                                fix=f"remove \"{prop}\" from prompts/en/{shot}.txt (and the cn/ko copies)"))

        hands = re.search(r"hands only|only (?:his|her) hands|only the hands|insert", low)
        count = re.search(r"\b(?:two|three|four|exactly two|exactly three) people\b|"
                          r"two people only|one person only|nobody else", low)
        if hands and count:
            out.append(dict(shot=shot, lane="lint", severity="critical", type="prompt-contradiction",
                            what="prompt asks for a hands-only insert AND states a person count; "
                                 "the model resolves that by putting a body in frame",
                            fix=f"drop the people-count line from prompts/en/{shot}.txt for an insert beat"))

        gone = re.search(r"has gone|has left|she is alone|he is alone|nobody else|only her\b|only him\b", low)
        if gone and re.search(r"two people only", low):
            out.append(dict(shot=shot, lane="lint", severity="high", type="prompt-contradiction",
                            what="the action says one character is gone, but the closing line still "
                                 "says 'two people only' — the model may put the absent character "
                                 "back in frame",
                            fix=f"change the closing count line in prompts/en/{shot}.txt to "
                                f"'one person only'"))

        loc = scene.loc.get(shot)
        if loc == "flat_door" and not re.search(r"one door|only door|single door|the leaf never|door never", low):
            out.append(dict(shot=shot, lane="lint", severity="medium", type="geography-unspecified",
                            what="door beat with no stated door geography — the plate has three openings "
                                 "(side wall, ahead, front door), so the model is free to show all three",
                            fix="state which single door she touches and where the others sit behind camera"))

        for name in cast_names():
            if name in text and f"@Image" not in text.split(name)[0][-80:]:
                pass  # character block presence is checked by the vision lane
    return out


# ------------------------------------------------------------------------ cv


def cut_scan(scene: Scene) -> list[dict]:
    """Flag takes that contain a hard frame jump (a cut inside one 'shot')."""
    out = []
    clips = sorted((scene.root / "clips").glob("*.mp4")) if not scene.clip else [scene.clip]
    for c in clips:
        r = run(["ffmpeg", "-v", "error", "-i", str(c), "-vf",
                 "select='gt(scene,0.35)',metadata=print:file=-", "-an", "-f", "null", "-"],
                stdin=subprocess.DEVNULL)
        n = r.stdout.count("scene_score")
        if n:
            out.append(dict(shot=c.stem, lane="cv", severity="medium", type="intra-take-cut",
                            what=f"{n} frame jump(s) above 0.35 inside one 6 s take — the beat "
                                 f"splits into more than one setup",
                            fix="watch 0.25 s frames around the jump; re-shoot if the room or "
                                "blocking changes across it"))
    return out


def _hist(path: Path):
    import cv2
    img = cv2.imread(str(path))
    if img is None:
        return None
    img = cv2.resize(img, (320, 180))
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1], None, [24, 24], [0, 180, 0, 256])
    cv2.normalize(h, h)
    return h


def set_drift(scene: Scene, frames: dict[str, list[Path]]) -> list[dict]:
    """Colour-histogram comparison against the location plate and against the
    other beats in the same room. Only outliers are reported."""
    import cv2
    import numpy as np

    out, by_loc = [], {}
    for b in scene.beats:
        loc = scene.loc.get(b["shot"])
        if loc and frames.get(b["shot"]):
            by_loc.setdefault(loc, []).append(b["shot"])

    for loc, shots in by_loc.items():
        if len(shots) < 3:
            continue
        hists = {}
        for s in shots:
            hs = [h for h in (_hist(p) for p in frames[s][:3]) if h is not None]
            if hs:
                hists[s] = np.mean(hs, axis=0)
        if len(hists) < 3:
            continue
        med = np.median(np.stack(list(hists.values())), axis=0)
        dist = {s: float(cv2.compareHist(h, med, cv2.HISTCMP_BHATTACHARYYA))
                for s, h in hists.items()}
        vals = list(dist.values())
        m = statistics.median(vals)
        mad = statistics.median([abs(x - m) for x in vals]) or 1e-6
        for s, d in dist.items():
            plate = scene.plate(s)
            dp = (float(cv2.compareHist(hists[s], _hist(plate), cv2.HISTCMP_BHATTACHARYYA))
                  if plate else None)
            outlier = d > m + SET_OUTLIER_K * mad and d > SET_OUTLIER_MIN
            plate_off = dp is not None and dp > 0.55
            if not (outlier or plate_off):
                continue
            out.append(dict(shot=s, lane="cv", severity="low", type="set-similarity",
                            score=round(d, 3),
                            plate_score=round(dp, 3) if dp is not None else None,
                            what=(f"colour-histogram distance {d:.2f} from the {loc} median "
                                  f"(others ~{m:.2f})" +
                                  (f", {dp:.2f} from the plate" if dp is not None else "") +
                                  " — advisory only, confirm on qa/set-<room>.jpg"),
                            fix="compare the furniture on the set sheet; re-shoot with the "
                                "location plate restated if it differs"))
    return out


def face_lane(scene: Scene, frames: dict[str, list[Path]]) -> list[dict]:
    """Character re-ID: a face matching Sal twice in one frame is a duplicate,
    and a face matching nobody is a stranger the prompt never asked for."""
    try:
        import cv2
        from insightface.app import FaceAnalysis
    except Exception as e:                                    # pragma: no cover
        return [dict(shot="-", lane="cv", severity="low", type="face-lane-unavailable",
                     what=f"insightface not importable: {e}", fix="pip install insightface onnxruntime")]

    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=(640, 640))

    def embeddings(path: Path):
        img = cv2.imread(str(path))
        if img is None:
            return []
        return [(f.normed_embedding, f.bbox, float(f.det_score)) for f in app.get(img)]

    plates = cast_plates(scene)
    refs, label = {}, {}
    for role, (display, path) in plates.items():
        e = embeddings(path)
        if e:
            refs[role] = max(e, key=lambda t: (t[1][2] - t[1][0]) * (t[1][3] - t[1][1]))[0]
            label[role] = display
    if not refs:
        return []

    def assign(e) -> str | None:
        """Name this face, or None if it is not confidently either character."""
        scores = sorted(((float(e @ r), n) for n, r in refs.items()), reverse=True)
        best, name = scores[0]
        second = scores[1][0] if len(scores) > 1 else -1.0
        if best < FACE_MATCH or best - second < FACE_MARGIN:
            return None
        return name

    out = []
    for shot, paths in frames.items():
        per_frame = [[(e, bb, ds) for e, bb, ds in embeddings(p) if ds >= FACE_DET_MIN]
                     for p in paths]
        for name in refs:
            dup = sum(1 for es in per_frame
                      if sum(1 for e, _b, _d in es if assign(e) == name) >= 2)
            if dup:
                out.append(dict(shot=shot, lane="cv", severity="critical", type="duplicate-person",
                                what=f"two or more faces assigned to {label[name]} in {dup} frame(s) — "
                                     f"the character is on screen twice",
                                fix=f"re-shoot the beat; state ONE {label[name]} and take the second body out"))
        strangers = sum(1 for es in per_frame for e, _b, _d in es if assign(e) is None)
        # A prompt that asks for a crowd is asking for strangers: the music lane's street
        # and rooftop shots always have guests behind the family, and a "stranger" row per
        # crowd shot buries the rows that matter. Only flag it when the shot is meant to
        # hold the cast alone.
        crowdy = re.search(r"crowd|guest|well-wisher|onlooker|background people|extras",
                           scene.prompt(shot).lower())
        if strangers and not crowdy:
            out.append(dict(shot=shot, lane="cv", severity="low", type="uncast-face",
                            what=f"{strangers} detected face(s) match none of the cast "
                                 f"({', '.join(sorted(label.values()))})",
                            fix="if a second role is meant to be in frame, give it a reference image"))
    return out


# -------------------------------------------------------------------- vision


def build_refs(scene: Scene, shot: str, text: str) -> tuple[list[Path], str]:
    refs, names = [], []
    plate = scene.plate(shot)
    labeled = []
    if plate:
        refs.append(plate)
        labeled.append(("Image 1", "the locked location plate"))
    for role, (display, path) in cast_plates(scene).items():
        if role.lower() in text.lower() or display.lower() in text.lower():
            refs.append(path)
            labeled.append((f"Image {len(refs)}", f"{display} reference"))
    if len(refs) > 1:
        names = ", ".join(f"{a} is {b}" for a, b in labeled[1:])
    return refs, (f"{names}." if names else "")


def constraints(text: str) -> str:
    lines = []
    low = text.lower()
    if re.search(r"two people only|exactly two", low):
        lines.append("The prompt asks for EXACTLY TWO people in frame.")
    if re.search(r"one person only", low):
        lines.append("The prompt asks for ONE person only in frame.")
    if re.search(r"hands only|only the hands|insert", low):
        lines.append("The prompt asks for a HANDS-ONLY insert: no body, no torso, no face.")
    if re.search(r"stay seated|seated|never stand", low):
        lines.append("The prompt requires both characters SEATED; nobody stands.")
    if re.search(r"door never|do not touch the door|the door stays", low):
        lines.append("The prompt says the door does not move.")
    return "\n".join("- " + l for l in lines)


def vision_beat(scene: Scene, b: dict, client, model: str, n_frames: int = 5) -> dict:
    from google.genai import types

    shot, start, length = b["shot"], b["start"], b["length"]
    text = scene.prompt(shot)
    src = scene.clip if scene.clip else scene.video
    base = start if not scene.clip else 0.0

    frames = []
    for i in range(n_frames):
        t = base + length * (0.08 + 0.84 * i / max(n_frames - 1, 1))
        p = grab(src, t, scene.root / "qa" / "frames" / f"{shot}-{i}.jpg")
        if p.exists() and p.stat().st_size:
            frames.append(p)
    if not frames:
        return dict(shot=shot, lane="vision", severity="low", type="no-frames",
                    what="could not extract frames", fix="check the cut path")

    refs, ref_line = build_refs(scene, shot, text)
    q = RUBRIC.format(refs=ref_line, prompt=text[:1800])

    parts = [q]
    for p in refs + frames:
        parts.append(types.Part.from_bytes(data=p.read_bytes(), mime_type="image/jpeg"))

    try:
        r = client.models.generate_content(
            model=model, contents=parts,
            config=types.GenerateContentConfig(
                temperature=0.0, max_output_tokens=2400,
                thinking_config=types.ThinkingConfig(thinking_budget=0)))
        raw = (r.text or "").strip()
    except Exception as e:                                     # pragma: no cover
        return dict(shot=shot, lane="vision", severity="low", type="vision-error",
                    what=f"{type(e).__name__}: {e}"[:200], fix="retry the beat")

    m = re.search(r"\{.*\}", raw, re.S)
    data = {}
    if m:
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            data = {}
    return dict(shot=shot, start=start, lane="vision", raw=data, text=raw[:1600],
                frames=[str(p) for p in frames])


def expected_bodies(text: str) -> int | None:
    """How many bodies the prompt actually asks for, or None if it never says."""
    low = text.lower()
    if re.search(r"hands only|only the hands|only his hands|only her hands|"
                 r"close insert on hands", low):
        return 0
    if re.search(r"one person only|she is alone|he is alone", low):
        return 1
    if re.search(r"two people only|exactly two|two-shot", low):
        return 2
    return None


def vision_rows(res: dict, loc: str | None = None, prompt_text: str = "") -> list[dict]:
    shot = res["shot"]
    d = res.get("raw") or {}
    out = []
    observed = d.get("observed_bodies")
    intended = d.get("intended_bodies")
    if not isinstance(intended, int):
        intended = expected_bodies(prompt_text)

    if isinstance(observed, int) and isinstance(intended, int):
        if intended == 0 and observed >= 2:
            out.append(dict(shot=shot, lane="vision", severity="critical", type="duplicate-person",
                            what=f"hands-only insert but {observed} bodies are in frame — a second "
                                 f"person was added to an insert",
                            fix="re-shoot; delete the people-count line and keep the shot on hands"))
        elif intended == 0 and observed == 1:
            out.append(dict(shot=shot, lane="vision", severity="medium", type="framing",
                            what="hands-only insert but a body is in frame",
                            fix="tighten to hands; re-shoot if it reads as a second person"))
        elif observed > intended:
            out.append(dict(shot=shot, lane="vision",
                            severity="critical" if observed - intended >= 2 else "high",
                            type="extra-person",
                            what=f"{observed} bodies in frame where the shot intends {intended}",
                            fix="re-shoot; state the count and take the extra body out of frame"))

    # An insert is *meant* to frame a hand with its body out of shot, so an arm that
    # does not reach a visible torso is only a fault when a body was intended.
    if d.get("arms_without_body") and (intended is None or intended >= 1):
        out.append(dict(shot=shot, lane="vision", severity="critical", type="duplicate-person",
                        what=f"{d['arms_without_body']} arm/hand cannot attach to a visible torso — "
                             f"a second body is implied",
                        fix="re-shoot; remove any people-count line from a hands-only insert"))

    fault_wardrobe = any(isinstance(f, dict) and f.get("type") == "wardrobe"
                         for f in (d.get("faults") or []))
    for w in d.get("wardrobe") or []:
        if fault_wardrobe:
            break
        if isinstance(w, dict) and w.get("matches_prompt") is False:
            out.append(dict(shot=shot, lane="vision", severity="critical", type="wardrobe",
                            what=f"{w.get('who','a character')} wears {w.get('garment','?')!r} but the "
                                 f"shot is written for a different wardrobe",
                            fix="re-shoot the beat, or fix the wardrobe line in the prompt"))

    doors = [x for x in (d.get("doors") or []) if isinstance(x, dict)]
    stray = [x for x in doors if x.get("intended") is False]
    exit_beat = bool(re.search(r"clos|leav|gone|goodbye|hug|out of the flat", prompt_text.lower()))
    if loc == "flat_door" and exit_beat and (len(doors) >= 3 or stray):
        out.append(dict(shot=shot, lane="vision", severity="critical", type="door-count",
                        what=f"{len(doors)} doors/doorways visible at the flat's entrance, "
                             f"{len(stray)} of them not intended: " +
                             "; ".join(str(x.get("where", "?")) for x in doors)[:220],
                        fix="state one front door and keep the side door / cased doorway out of frame"))

    for f in d.get("faults") or []:
        if not isinstance(f, dict):
            continue
        out.append(dict(shot=shot, lane="vision",
                        severity="critical" if f.get("type") in
                        ("duplicate-person", "extra-person", "door-count", "wardrobe") else "medium",
                        type=str(f.get("type", "fault")),
                        subject=str(f.get("subject", ""))[:40],
                        at=start_sec(res, f.get("at_seconds")),
                        what=str(f.get("what", ""))[:300],
                        fix="re-shoot the beat"))

    plate = (d.get("set") or {}).get("plate") or {}
    shot_attrs = (d.get("set") or {}).get("shot") or {}
    diffs = []
    for k in ("pattern", "dominant_colour", "seat_cushions", "arm_shape", "throw_pillows"):
        a, b = plate.get(k), shot_attrs.get(k)
        if a and b and str(a).strip().lower() != str(b).strip().lower():
            diffs.append(f"{k}: plate={a} shot={b}")
    if diffs:
        out.append(dict(shot=shot, lane="vision", severity="medium", type="set",
                        what="set attributes differ from the plate — " + "; ".join(diffs),
                        fix="confirm on qa/set-<room>.jpg; re-shoot against the plate"))
    return out


def start_sec(res: dict, at) -> float | None:
    try:
        return round(float(res.get("start", 0)) + float(at), 2)
    except (TypeError, ValueError):
        return None


def set_sheets(scene: Scene, frames: dict[str, list[Path]], outdir: Path) -> list[Path]:
    """One labelled contact sheet per location: the plate plus every beat in it.

    Set drift (a sofa that changes shape or fabric between shots) is the one fault
    a vision model does not see: asked to compare four visibly different couches,
    gemini-3.8-flash called all four the same. A human spots it in two seconds on
    this sheet, so the tool's job is to build the comparison, not to judge it.
    """
    import cv2
    import numpy as np

    by_loc: dict[str, list[str]] = {}
    for b in scene.beats:
        loc = scene.loc.get(b["shot"])
        if loc:
            by_loc.setdefault(loc, []).append(b["shot"])

    made = []
    TW, TH, LBL = 320, 180, 20
    for loc, shots in by_loc.items():
        tiles = []
        plate = scene.root / "samples" / f"{loc}.jpg"
        if plate.exists():
            tiles.append((plate, "PLATE " + loc))
        for s in shots:
            if frames.get(s) and frames[s][1].exists():
                tiles.append((frames[s][1], s))
        if len(tiles) < 2:
            continue
        cols = min(6, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        sheet = np.full((rows * (TH + LBL), cols * TW, 3), 18, np.uint8)
        for i, (p, label) in enumerate(tiles):
            im = cv2.imread(str(p))
            if im is None:
                continue
            r, c = divmod(i, cols)
            im = cv2.resize(im, (TW, TH))
            y, x = r * (TH + LBL), c * TW
            sheet[y:y + TH, x:x + TW] = im
            cv2.rectangle(sheet, (x, y + TH), (x + TW, y + TH + LBL), (18, 18, 18), -1)
            cv2.putText(sheet, label, (x + 4, y + TH + 15), cv2.FONT_HERSHEY_SIMPLEX,
                        0.45, (230, 230, 230), 1, cv2.LINE_AA)
        out = outdir / f"set-{loc}.jpg"
        cv2.imwrite(str(out), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
        made.append(out)
    return made


# -------------------------------------------------------------------- report


def canon(r: dict) -> str:
    """Collapse the model's free-form subject into a stable tag so one fault
    repeated across beats is one row."""
    t = (r.get("type") or "").lower()
    w = ((r.get("subject") or "") + " " + (r.get("what") or "")).lower()
    if t == "duplicate-person":
        return "duplicate body"
    if t == "extra-person":
        return "extra body in frame"
    if re.search(r"badge|shield|lanyard|credential", w):
        return "wardrobe: badge on Sal"
    if re.search(r"boot|shoe|sock|footwear", w):
        return "wardrobe: Mina footwear"
    if re.search(r"coat rack|hallway|mirror|rack", w):
        return "set: hallway furniture"
    if re.search(r"\bcoat\b", w) and re.search(r"wear|missing|has no|without", w):
        return "wardrobe: Sal's coat"
    if t == "door-count":
        return "extra doorway at the entrance"
    if t == "leftover-prop":
        return "prompt leftover: the iron"
    if t == "prompt-contradiction":
        return "prompt contradiction"
    if t == "geography-unspecified":
        return "door geography not stated"
    if t in ("set", "set-similarity"):
        return "set drift (advisory)"
    if t == "uncast-face":
        return "uncast face"
    if t == "framing":
        return "insert not tight enough"
    if t == "missing-person":
        return "character missing from frame"
    if t == "prop":
        return "prop continuity"
    if t == "wardrobe":
        return "wardrobe: other"
    return t or "other"


def report(scene: Scene, rows: list[dict], outdir: Path) -> None:
    """Group findings by (lane, type, subject) so a fault repeated across beats is
    one row with a beat list, not fifteen rows."""
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "faults.json").write_text(json.dumps(rows, indent=2))

    seen, uniq = set(), []
    for r in rows:
        key = (r.get("shot"), canon(r))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)

    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    groups: dict[tuple, dict] = {}
    for r in uniq:
        key = (r.get("lane"), r.get("type"), canon(r))
        g = groups.setdefault(key, dict(beats=[], sev=r.get("severity", "low"), texts=[],
                                        what=r.get("what", ""), fix=r.get("fix", "")))
        g["beats"].append(r.get("shot", "-"))
        g["texts"].append(r.get("what", ""))
        if rank.get(r.get("severity"), 9) < rank.get(g["sev"], 9):
            g["sev"], g["fix"] = r.get("severity"), r.get("fix", "")
    for g in groups.values():
        if g["texts"]:
            g["what"] = max(set(g["texts"]), key=g["texts"].count)

    ordered = sorted(groups.items(), key=lambda kv: (rank.get(kv[1]["sev"], 9), -len(kv[1]["beats"])))

    lines = [f"# QA — {scene.root.name}", "",
             f"{len(uniq)} finding(s) in {len(groups)} pattern(s). This is a review sheet: "
             f"confirm each on `qa/frames/` or the `qa/set-*.jpg` sheets before paying for a re-shoot.",
             "",
             "| sev | lane | type | subject | beats | what |",
             "|---|---|---|---|---|---|"]
    for (_lane, typ, subj), g in ordered:
        bs = sorted(set(g["beats"]))
        beats = ", ".join(bs[:10]) + (f" +{len(bs) - 10} more" if len(bs) > 10 else "")
        lines.append(f"| {g['sev']} | {_lane} | {typ} | {subj or typ} | {beats} | {g['what']} |")

    blocking = [(k, g) for k, g in ordered if g["sev"] in ("critical", "high")]
    lines += ["", "## Re-shoot list", ""]
    if blocking:
        for (_lane, typ, subj), g in blocking:
            lines.append(f"- **{subj or typ}** ({', '.join(sorted(set(g['beats'])))}): {g['what']}")
    else:
        lines.append("- nothing blocking")

    sheets = sorted(outdir.glob("set-*.jpg"))
    if sheets:
        lines += ["", "## Set sheets — check these by eye", "",
                  "Set drift is the one fault a vision model does not see: asked to compare four "
                  "visibly different couches it called them identical. Review the sheet instead.", ""]
        lines += [f"- [{p.name}]({p.name})" for p in sheets]

    (outdir / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


# ---------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--clip", type=Path)
    ap.add_argument("--shot")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--lint", action="store_true")
    ap.add_argument("--cv", action="store_true")
    ap.add_argument("--vision", action="store_true")
    ap.add_argument("--no-vision", action="store_true")
    ap.add_argument("--model", default="gemini-3.8-flash")
    ap.add_argument("--frames", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--reuse", action="store_true",
                    help="rebuild the report from qa/vision-raw.json instead of calling the model")
    a = ap.parse_args()

    scene = Scene(Path(a.scene), clip=a.clip, shot=a.shot)
    if not scene.beats:
        sys.exit(f"no shots found in {a.scene}")
    if not any(scene.prompt(b["shot"]) for b in scene.beats):
        # Silently treating every shot as prompt-less made the lint lane find nothing and
        # the crowd rule flag every guest (measured 2026-12-06 on a project whose prompts
        # were one directory away). Say it rather than produce a report that looks clean.
        print(f"qa: no prompts found under {a.scene}/prompts/ — the lint lane and the "
              f"prompt-based rules cannot run", file=sys.stderr)

    do_all = a.all or not (a.lint or a.cv or a.vision)
    rows: list[dict] = []

    if do_all or a.lint:
        rows += lint(scene)

    frames: dict[str, list[Path]] = {}
    for b in scene.beats:
        src = scene.clip if scene.clip else scene.video
        base = 0.0 if scene.clip else b["start"]
        frames[b["shot"]] = [
            grab(src, base + b["length"] * f,
                 scene.root / "qa" / "frames" / f"{b['shot']}-{i}.jpg")
            for i, f in enumerate((0.08, 0.3, 0.55, 0.8))]

    if do_all or a.cv:
        rows += cut_scan(scene) if not scene.clip else []
        rows += set_drift(scene, frames)
        rows += face_lane(scene, frames)
        sheets = set_sheets(scene, frames, scene.root / "qa")
        if sheets:
            print("set sheets:", " ".join(str(s) for s in sheets))

    if (do_all or a.vision) and not a.no_vision:
        from google import genai
        tok = os.environ.get("GEMINI_API_KEY") or \
            Path(os.path.expanduser("~/.config/gemini/token")).read_text().strip()
        rawp = scene.root / "qa" / "vision-raw.json"
        if a.reuse and rawp.exists():
            results = json.loads(rawp.read_text())
            print(f"reusing {len(results)} vision result(s) from {rawp}")
        else:
            client = genai.Client(api_key=tok)
            with ThreadPoolExecutor(max_workers=a.parallel) as ex:
                results = list(ex.map(lambda b: vision_beat(scene, b, client, a.model, a.frames),
                                      scene.beats))
        for r in results:
            rows += vision_rows(r, scene.loc.get(r["shot"]), scene.prompt(r["shot"]))
        (scene.root / "qa" / "vision-raw.json").write_text(json.dumps(results, indent=2, default=str))

    report(scene, rows, scene.root / "qa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
