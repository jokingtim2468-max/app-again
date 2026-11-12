"""Render a promo job: Blender frames, then an H.264 mp4 through ffmpeg.

Command line (inside Blender, or with bpy installed in a Python 3.11 venv):
    blender --background --python video/blender/run.py -- --job job.json
    python video/blender/run.py -- --job job.json            (bpy module)
    python video/blender/run.py -- --job job.json --plan-only  (no Blender needed)

From Python with bpy:
    import run
    run.run_job("job.json", progress=print)

Progress lines go to stdout as:  PROGRESS <0-100> <message>
Relative paths in the job resolve against the repo root (the parent of video/).
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from motion import CharState, Dims, Samples, apply_samples, run_action, validate_action  # noqa: E402
from schema_check import load_schema, validate_job  # noqa: E402
import cameras  # noqa: E402
import props as propmod  # noqa: E402

FPS = 30


class JobError(ValueError):
    pass


def emit(pct, msg):
    """Progress line the app parses. pct is clamped to 0..100."""
    pct = max(0, min(100, int(round(pct))))
    print(f"PROGRESS {pct} {msg}", flush=True)


def resolve(path):
    return path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)


def load_job(job):
    """Accept a dict or a path to a JSON file. Returns a validated dict."""
    if isinstance(job, str):
        # the job file itself: as given (relative to the working directory), else from the repo root
        job_path = job if os.path.exists(job) else resolve(job)
        with open(job_path, "r", encoding="utf-8") as fh:
            job = json.load(fh)
    errors = validate_job(job, load_schema())
    if not errors:
        for si, shot in enumerate(job["shots"]):
            for ai, act in enumerate(shot["actions"]):
                try:
                    validate_action(act["action"], act.get("params", {}))
                except ValueError as exc:
                    errors.append(f"$.shots[{si}].actions[{ai}]: {exc}")
    if not errors:
        errors += _check_targets(job)
    if errors:
        raise JobError("invalid job:\n  " + "\n  ".join(errors))
    job.setdefault("fps", FPS)
    job.setdefault("engine", "eevee")
    job.setdefault("keep_frames", False)
    job.setdefault("preview_scale", 1.0)
    job.setdefault("resolution_scale", job["preview_scale"])
    job.setdefault("samples", 48)
    return job


def _check_targets(job):
    """Cross-field checks for the gun actions: the target must be another character."""
    ids = {c["id"] for c in job["characters"]}
    errors = []
    for si, shot in enumerate(job["shots"]):
        for ai, act in enumerate(shot["actions"]):
            tc = act.get("params", {}).get("target_character")
            if tc is None:
                continue
            where = f"$.shots[{si}].actions[{ai}].params.target_character"
            if tc not in ids:
                errors.append(f"{where}: unknown character '{tc}'")
            elif tc == act["character"]:
                errors.append(f"{where}: a character cannot target itself")
    return errors


class Plan:
    def __init__(self, fps, total, shot_ranges, timeline, camera_tracks, actions, warnings):
        self.fps = fps
        self.total = total
        self.shot_ranges = shot_ranges          # [(start0, n)] per shot, 0-based global frames
        self.timeline = timeline                # {id: Samples}
        self.camera_tracks = camera_tracks      # one CameraTrack per shot
        self.actions = actions                  # [{character, action, start_frame, frames, info}]
        self.warnings = warnings

    def summary(self):
        events = [dict(e, character=cid) for cid, s in self.timeline.items() for e in s.events]
        return {
            "frames": self.total,
            "seconds": round(self.total / float(self.fps), 3),
            "shots": [{"start_frame": s, "frames": n} for s, n in self.shot_ranges],
            "actions": self.actions,
            "events": sorted(events, key=lambda e: e["frame"]),
            "warnings": self.warnings,
        }


def _idle_pad(state, dims, n, fps):
    """n frames of idle, exactly."""
    from motion import idle
    out = idle(state, dims, fps, n / float(fps))
    out.truncate(n)
    return out


def plan_job(job, dims_for=None, ground=None):
    """Plan every character's motion and every shot's camera. Pure Python when ground is None.

    dims_for: {char_id: Dims}. Defaults to a generic monkey.
    ground:   optional f(x, y) -> z or None.
    """
    job = load_job(job)
    fps = int(job.get("fps", FPS))
    chars = job["characters"]
    ids = [c["id"] for c in chars]
    dims_for = dict(dims_for or {})
    for cid in ids:
        dims_for.setdefault(cid, Dims())

    states = {}
    for c in chars:
        cid = c["id"]
        sx, sy, sz = (float(v) for v in c["start"])
        gz = ground(sx, sy) if ground else None
        ground_z = sz if gz is None else gz
        states[cid] = CharState.at_start((sx, sy, ground_z), float(c.get("facing", 0.0)),
                                         dims_for[cid], ground)
    timeline = {cid: Samples() for cid in ids}
    shot_ranges, actions, warnings = [], [], []
    cursor = 0
    for si, shot in enumerate(job["shots"]):
        n_shot = max(1, int(round(float(shot["duration"]) * fps)))
        shot_ranges.append((cursor, n_shot))
        # aim targets are read at the start of the shot, so the order of characters does not matter
        ctx = {"head_points": {cid: (states[cid].root[0], states[cid].root[1],
                                     states[cid].root[2] + 0.8 * dims_for[cid].reach) for cid in ids}}
        for cid in ids:
            dims = dims_for[cid]
            seg = Samples()
            state = states[cid]
            mine = [a for a in shot["actions"] if a["character"] == cid]
            for a in mine:
                if "start" in a:
                    want = int(round(float(a["start"]) * fps))
                else:
                    want = seg.n
                if want > n_shot:
                    warnings.append(f"shot {si}: {cid} {a['action']} starts after the shot ends; skipped")
                    continue
                if want > seg.n:
                    seg.extend(_idle_pad(state, dims, want - seg.n, fps))
                    state = seg.last_state(dims)
                if seg.n >= n_shot:
                    warnings.append(f"shot {si}: {cid} {a['action']} has no room left; skipped")
                    continue
                sm, info = run_action(a["action"], state, dims, fps, a.get("params", {}), ground, ctx)
                room = n_shot - seg.n
                if sm.n > room:
                    warnings.append(f"shot {si}: {cid} {a['action']} needs {sm.n} frames but only "
                                    f"{room} are left; cut short (lengthen the shot or the duration)")
                    sm.truncate(room)
                actions.append({"shot": si, "character": cid, "action": a["action"],
                                "start_frame": cursor + seg.n, "frames": sm.n,
                                "info": {k: v for k, v in (info or {}).items()
                                         if isinstance(v, (int, float, str))}})
                seg.extend(sm)
                state = seg.last_state(dims)
            if seg.n < n_shot:
                seg.extend(_idle_pad(state, dims, n_shot - seg.n, fps))
            states[cid] = seg.last_state(dims) if seg.n else states[cid]
            timeline[cid].extend(seg)
        cursor += n_shot

    camera_tracks = []
    for si, shot in enumerate(job["shots"]):
        start0, n = shot_ranges[si]
        track = cameras.plan_camera(shot["camera"], timeline, start0, n, fps, dims_for, ids[0])
        camera_tracks.append(track)
    return Plan(fps, cursor, shot_ranges, timeline, camera_tracks, actions, warnings)


def find_ffmpeg():
    """FFMPEG_BIN, then ffmpeg-static in node_modules, then ffmpeg on PATH."""
    env = os.environ.get("FFMPEG_BIN")
    if env and os.path.exists(env):
        return env
    static = os.path.join(REPO_ROOT, "node_modules", "ffmpeg-static", "ffmpeg")
    if os.path.exists(static) and os.access(static, os.X_OK):
        return static
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise JobError("ffmpeg not found: set FFMPEG_BIN, run npm install (ffmpeg-static), or install ffmpeg")


def encode(frames_dir, out_path, fps, ffmpeg=None):
    ffmpeg = ffmpeg or find_ffmpeg()
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps),
           "-i", os.path.join(frames_dir, "frame_%06d.png"),
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)
    return out_path


def render_job(job, progress=emit):
    """Render with Blender. Requires bpy (run inside Blender or with the bpy module)."""
    import bpy  # type: ignore
    import rig as rigmod
    import scene

    job = load_job(job)
    progress(0, "validated job")
    out_path = resolve(job["output"])
    base = os.path.splitext(out_path)[0]
    frames_dir = base + "_frames"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = scene.setup_render(job["format"], job["engine"], float(job["resolution_scale"]),
                            samples=int(job.get("samples", 48)))
    progress(5, "rendering setup done")

    map_meshes = scene.import_model(resolve(job["map"]))
    progress(8, f"imported map ({len(map_meshes)} meshes)")

    rigs, dims_for, char_objs, guns = {}, {}, [], {}
    for i, c in enumerate(job["characters"]):
        meshes = scene.import_model(resolve(c["model"]))
        if len(meshes) > 1:
            bpy.ops.object.select_all(action="DESELECT")
            for m in meshes:
                m.select_set(True)
            bpy.context.view_layer.objects.active = meshes[0]
            bpy.ops.object.join()
            meshes = [bpy.context.view_layer.objects.active]
        mesh = meshes[0]
        mesh.name = f"{c['id']}_mesh"
        r = rigmod.auto_rig(mesh, prefix=f"{c['id']}_")
        rigs[c["id"]] = r
        dims_for[c["id"]] = r.dims
        char_objs += [r.mesh, r.armature, *r.hand_targets.values(), *r.pole_targets.values(), r.look_target]
        for p in c.get("props", []):
            obj = attach_prop(c["id"], r, p)
            char_objs.append(obj)
            if p["id"] == "revolver":
                guns[c["id"]] = obj
        progress(8 + 6 * (i + 1) / len(job["characters"]), f"rigged {c['id']} ({r.weight_method})")

    ground = scene.make_ground_fn(map_meshes, char_objs)
    plan = plan_job(job, dims_for=dims_for, ground=ground)
    for w in plan.warnings:
        print(f"WARN {w}", flush=True)
    progress(22, f"planned {plan.total} frames ({plan.total / float(plan.fps):.1f}s)")

    for cid, r in rigs.items():
        apply_character(r, plan.timeline[cid])
    progress(30, "keyed character motion")

    for ev in plan.summary()["events"]:
        if ev["kind"] == "muzzle_flash" and ev["character"] in guns:
            scene.add_muzzle_flash(guns[ev["character"]], propmod.MUZZLE, 1 + ev["frame"])
        elif ev["kind"] == "muzzle_flash":
            print(f"WARN {ev['character']} fired without a revolver prop; no flash", flush=True)

    first = plan.timeline[job["characters"][0]["id"]].root[0]
    scene.add_three_point_lighting(first)

    cams = []
    for si, (track, (start0, n)) in enumerate(zip(plan.camera_tracks, plan.shot_ranges)):
        cam = scene.make_camera(f"shot{si:02d}_cam", track.lens)
        scene.key_camera(cam, track, 1 + start0)
        cams.append((cam, start0, n))
    progress(34, f"built {len(cams)} camera shots")

    sc.frame_start = 1
    sc.frame_end = plan.total
    os.makedirs(frames_dir, exist_ok=True)
    done = 0
    last_pct = -1
    for cam, start0, n in cams:
        sc.camera = cam
        for i in range(n):
            frame = 1 + start0 + i
            sc.frame_set(frame)
            sc.render.filepath = os.path.join(frames_dir, f"frame_{frame:06d}.png")
            bpy.ops.render.render(write_still=True)
            done += 1
            pct = 34 + 56 * done / float(plan.total)
            if int(pct) != last_pct:
                last_pct = int(pct)
                progress(pct, f"rendered frame {done}/{plan.total}")
    progress(90, "encoding mp4")
    encode(frames_dir, out_path, plan.fps)
    if not job.get("keep_frames"):
        shutil.rmtree(frames_dir, ignore_errors=True)
    progress(100, f"done: {out_path}")
    return out_path


def apply_character(r, samples):
    apply_samples(samples, r, start_frame=1)


def attach_prop(cid, r, spec):
    """Import a prop and attach it to a bone with a Child Of constraint.

    offset is in the bone's local frame (metres), rotation is XYZ Euler in degrees.
    """
    import bpy  # type: ignore
    import scene
    path = resolve(propmod.PROP_FILES[spec["id"]])
    if not os.path.exists(path):
        raise JobError(f"prop file missing: {path} (run video/blender/props.py to build it)")
    if spec["bone"] not in r.armature.data.bones:
        raise JobError(f"character '{cid}' has no bone '{spec['bone']}' for prop '{spec['id']}'")
    meshes = scene.import_model(path)
    if len(meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        meshes = [bpy.context.view_layer.objects.active]
    obj = meshes[0]
    obj.name = f"{cid}_{spec['id']}"
    scene.attach_prop(obj, r.armature, spec["bone"], spec.get("offset", [0, 0, 0]),
                      spec.get("rotation", [0, 0, 0]))
    return obj


def run_job(job, progress=emit):
    return render_job(job, progress)


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description="Render a Monkee Mystery promo job.")
    p.add_argument("--job", required=True, help="job JSON (see job.schema.json)")
    p.add_argument("--plan-only", action="store_true", help="plan motion and print a summary, no render")
    p.add_argument("--validate-only", action="store_true", help="check the job against the schema and exit")
    args = p.parse_args(argv)
    try:
        job = load_job(args.job)
        if args.validate_only:
            print("OK", flush=True)
            return 0
        if args.plan_only:
            plan = plan_job(job)
            print(json.dumps(plan.summary(), indent=2))
            return 0
        render_job(job)
        return 0
    except JobError as exc:
        emit(0, "failed: invalid job")
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
