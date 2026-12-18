"""Read course recordings and construct a causal, fixed-rate alignment plan.

This module has no LeRobot dependency. It never changes a source recording.
"""
import bisect
import hashlib
import json
import math
from pathlib import Path

ARM = [f"panda_joint{i}" for i in range(1, 8)]
IMAGE_KEY = "observation.images.wrist"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_recording(run):
    run = Path(run)
    stamps_path = run / "camera/frame_stamps.json"
    ros_path = run / "ros/messages.jsonl"
    stamps = json.loads(stamps_path.read_text())
    if not stamps or not all(isinstance(t, (int, float)) and math.isfinite(t) for t in stamps):
        raise ValueError("Camera timestamps must be a nonempty list of finite seconds")
    if any(b <= a for a, b in zip(stamps, stamps[1:])):
        raise ValueError("Camera timestamps reset or repeat; provide separate uninterrupted recordings")
    frames = []
    for p in sorted((run / "camera/frames").glob("*.jpg")):
        if not p.stem.isdigit() or int(p.stem) >= len(stamps):
            raise ValueError(f"RGB filename must index frame_stamps.json: {p.name}")
        index = int(p.stem)
        frames.append(dict(index=index, stamp=stamps[index], path=p.relative_to(run).as_posix(), sha256=sha256(p)))
    frames.sort(key=lambda f: f["index"])
    if not frames or len({f['index'] for f in frames}) != len(frames):
        raise ValueError("Missing RGB files or duplicate frame indices")
    rows = {"joint_state": [], "arm_command": []}
    last = {}
    rejected = []
    for line_number, line in enumerate(ros_path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        record = json.loads(line)
        kind = record.get("kind")
        if kind not in rows:
            continue
        stamp = float(record["stamp"])
        if not math.isfinite(stamp) or stamp < last.get(kind, -math.inf):
            raise ValueError(f"Invalid/reset {kind} clock at ROS line {line_number}; split source recordings")
        last[kind] = stamp
        message = record["message"]
        names, positions = message.get("name", []), message.get("position", [])
        values = dict(zip(names, positions))
        if (len(names) != len(positions) or len(set(names)) != len(names)
                or not all(n in values and isinstance(values[n], (int, float))
                           and math.isfinite(values[n]) for n in ARM)):
            rejected.append(dict(line=line_number, kind=kind, stamp=stamp, reason="invalid_seven_joint_vector"))
            continue
        rows[kind].append(dict(stamp=stamp, values=[values[n] for n in ARM], line=line_number))
    if not all(rows.values()):
        raise ValueError("Both recorded joint states and arm commands are required")
    hashes = {"camera/frame_stamps.json": sha256(stamps_path), "ros/messages.jsonl": sha256(ros_path)}
    # Ignore JSON formatting, unrelated topics and source line numbers when grouping.
    # Sparse/full RGB exports of one recording must stay in the same train/eval group.
    identity = {'camera_stamps': [float(t) for t in stamps],
                **{kind: [[r['stamp'], [float(v) for v in r['values']]] for r in stream]
                   for kind, stream in rows.items()}}
    group = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    manifest = dict(source_group_id=group, files=hashes, images=frames, rejected_ros_rows=rejected)
    return dict(run=run, stamps=stamps, frames=frames, states=rows["joint_state"],
                actions=rows["arm_command"], manifest=manifest)


def align(recording, fps, max_image_age, max_gap):
    if not isinstance(fps, int) or not 1 <= fps <= 120:
        raise ValueError("FPS must be an integer from 1 to 120")
    if not all(math.isfinite(x) and x > 0 for x in (max_image_age, max_gap)):
        raise ValueError("Maximum image age and time gap must be finite and positive")
    origin, end = recording["stamps"][0], recording["stamps"][-1]
    count = math.floor((end - origin) * fps) + 1
    if count > 1_000_000:
        raise ValueError("Too many grid points; reduce FPS or split the recording")
    frames, states, actions = (recording[k] for k in ("frames", "states", "actions"))
    ti, ts, ta = ([row["stamp"] for row in stream] for stream in (frames, states, actions))
    segments, rejected, current = [], [], []
    for grid_index in range(count):
        t = origin + grid_index / fps
        ii, si, ai = bisect.bisect_right(ti, t)-1, bisect.bisect_right(ts, t)-1, bisect.bisect_left(ta, t)
        reasons = []
        if ii < 0: reasons.append("no_past_rgb")
        elif t-ti[ii] > max_image_age + 1e-9: reasons.append("rgb_too_old")
        if si < 0: reasons.append("no_past_state")
        elif t-ts[si] > max_gap + 1e-9: reasons.append("state_too_old")
        if ai == len(ta): reasons.append("no_future_command")
        elif ta[ai]-t > max_gap + 1e-9: reasons.append("command_too_far")
        if reasons:
            rejected.append(dict(grid_index=grid_index, grid_stamp_s=t, reasons=reasons))
            if current:
                segments.append(current)
                current = []
            continue
        current.append(dict(grid_index=grid_index, grid_stamp_s=t,
                            rgb=frames[ii]["path"], rgb_index=frames[ii]["index"],
                            rgb_sha256=frames[ii]["sha256"], rgb_stamp_s=ti[ii],
                            state_stamp_s=ts[si], action_stamp_s=ta[ai],
                            state_line=states[si]["line"], action_line=actions[ai]["line"],
                            state=states[si]["values"], action=actions[ai]["values"],
                            image_age_s=t-ti[ii], state_age_s=t-ts[si], action_lead_s=ta[ai]-t))
    if current:
        segments.append(current)
    return dict(origin_s=origin, grid_count=count, segments=segments, rejected=rejected)


def versions():
    import importlib.metadata
    import platform
    names = ["lerobot", "torch", "torchvision", "torchcodec", "av", "datasets", "pyarrow", "numpy", "Pillow"]
    return {"python": platform.python_version(), **{n: importlib.metadata.version(n) for n in names}}
