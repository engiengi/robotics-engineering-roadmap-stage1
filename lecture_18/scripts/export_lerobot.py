"""Export real course recordings using the official LeRobot v3 writer (CPU)."""
import argparse
import json
import shutil
import uuid
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import numpy as np
from PIL import Image
from lerobot.datasets.lerobot_dataset import LeRobotDataset

from lerobot_recording import ARM, IMAGE_KEY, align, read_recording, versions


def export(runs, output, instructions, fps=2, max_image_age=.75, max_gap=.12):
    output = Path(output)
    runs = [latest_path(run) for run in runs]
    if len(instructions) == 1:
        instructions = instructions * len(runs)
    if len(instructions) != len(runs) or not all(s.strip() for s in instructions):
        raise ValueError("Provide one instruction, or one --instruction for each --run")
    recordings, plans, manifests = [], [], []
    size = None
    for run, instruction in zip(runs, instructions):
        if output.resolve().is_relative_to(Path(run).resolve()):
            raise ValueError("Output must be outside the original recording")
        rec = read_recording(run)
        if any(m['source_group_id'] == rec['manifest']['source_group_id'] for m in manifests):
            raise ValueError("Duplicate source recording (including sparse/full variants); do not duplicate demonstrations")
        plan = align(rec, fps, max_image_age, max_gap)
        if not plan['segments']:
            raise ValueError("No valid fixed-FPS segment; inspect RGB coverage and time-gap limits")
        for frame in rec['frames']:
            with Image.open(Path(run) / frame['path']) as im:
                im.load()
                if size is None: size = im.size
                if im.size != size or im.width % 2 or im.height % 2:
                    raise ValueError("All RGB images must have the same even width/height for MP4")
        manifests.append({**rec['manifest'], 'instruction': instruction, 'grid_origin_s': plan['origin_s'],
                          'grid_count': plan['grid_count'], 'rejected_grid_points': plan['rejected']})
        recordings.append(rec)
        plans.append(plan)
    w, h = size
    features = {IMAGE_KEY: dict(dtype='video', shape=(h, w, 3), names=['height', 'width', 'channels']),
                'observation.state': dict(dtype='float32', shape=(7,), names=ARM),
                'action': dict(dtype='float32', shape=(7,), names=ARM)}
    float_fields = ['grid_stamp_s', 'rgb_stamp_s', 'state_stamp_s', 'action_stamp_s']
    int_fields = ['run_index', 'grid_index', 'rgb_index', 'state_line', 'action_line']
    for name in float_fields + int_fields:
        features['source.' + name] = dict(dtype='float64' if name in float_fields else 'int64', shape=(1,), names=[name])
    output = new_dir(output)
    staging = output.with_name(output.name + '.partial-' + uuid.uuid4().hex[:8])
    dataset = None
    rows, episodes = [], []
    try:
        dataset = LeRobotDataset.create(repo_id='course/panda-pick', root=staging, fps=fps,
                                        robot_type='panda_arm_7dof', features=features, use_videos=True,
                                        vcodec='libsvtav1', video_backend='pyav', encoder_threads=2)
        for run_index, (rec, plan, instruction) in enumerate(zip(recordings, plans, instructions)):
            for segment in plan['segments']:
                episode_index, start = len(episodes), len(rows)
                for frame_index, row in enumerate(segment):
                    row = {**row, 'run_index': run_index, 'episode_index': episode_index, 'frame_index': frame_index,
                           'index': len(rows), 'timestamp': frame_index/fps}
                    with Image.open(rec['run'] / row['rgb']) as im:
                        frame = {IMAGE_KEY: np.array(im.convert('RGB')), 'task': instruction,
                                 'observation.state': np.asarray(row['state'], dtype=np.float32),
                                 'action': np.asarray(row['action'], dtype=np.float32)}
                    for name in float_fields + int_fields:
                        frame['source.' + name] = np.array([row[name]], dtype=np.float64 if name in float_fields else np.int64)
                    dataset.add_frame(frame)
                    rows.append(row)
                dataset.save_episode()
                episodes.append(dict(episode_index=episode_index, run_index=run_index,
                                     source_group_id=rec['manifest']['source_group_id'],
                                     dataset_from_index=start, dataset_to_index=len(rows),
                                     source_grid_start=segment[0]['grid_index'], source_grid_end=segment[-1]['grid_index'],
                                     source_start_s=segment[0]['grid_stamp_s'], source_end_s=segment[-1]['grid_stamp_s']))
        dataset.finalize()
        dataset = None
        provenance = dict(schema_version=1, fps=fps, max_image_age=max_image_age, max_gap=max_gap,
                          action_space='absolute_joint_position', units='rad', joint_names=ARM, gripper_included=False,
                          alignment='past-or-equal RGB/state; future-or-equal first command; gaps split episodes',
                          source_runs=manifests, episodes=episodes, rows=rows, versions=versions())
        (staging/'provenance.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
        # Publication happens only after writers have closed and all sidecars exist.
        staging.rename(output)
    except BaseException:
        if dataset is not None:
            dataset.finalize()
        if staging.exists(): shutil.rmtree(staging)
        raise
    rejected = sum(len(p['rejected']) for p in plans)
    print(f"EXPORT v3.0 fps={fps} frames={len(rows)} episodes={len(episodes)} rejected_grid_points={rejected}")
    print(f"ACTION absolute_joint_position rad | joints=7 | gripper=False | codec=AV1 CPU")
    print(f"FILES data/ videos/ meta/ provenance.json | output={output.name}")
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, action='append', required=True, help='Repeat for separate source recordings')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--instruction', action='append', required=True)
    parser.add_argument('--fps', type=int, default=2)
    parser.add_argument('--max-image-age', type=float, default=.75)
    parser.add_argument('--max-gap', type=float, default=.12)
    args = parser.parse_args()
    export(args.run, args.output, args.instruction, args.fps, args.max_image_age, args.max_gap)


if __name__ == '__main__':
    main()
