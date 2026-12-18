"""Read an official LeRobot v3 dataset through a real CPU DataLoader and audit it."""
import argparse
import json
import math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import av
import numpy as np
import pyarrow.parquet as pq
import torch
from PIL import Image
from torch.utils.data import DataLoader
from lerobot.datasets.lerobot_dataset import LeRobotDataset

from lerobot_recording import ARM, IMAGE_KEY, read_recording, versions


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tensor_json(value):
    return value.tolist() if isinstance(value, (torch.Tensor, np.ndarray)) else value


def batch_summary(batch):
    keys = ['index', 'episode_index', 'frame_index', 'timestamp', 'observation.state', 'action',
            'action_is_pad', 'source.grid_index', 'source.run_index', 'task']
    result = {k: tensor_json(batch[k]) for k in keys}
    result['action_valid_mask'] = (~batch['action_is_pad']).tolist()
    result['rgb_shape'] = list(batch[IMAGE_KEY].shape)
    result['action_shape'] = list(batch['action'].shape)
    return result


def inspect(dataset_path, runs, output, horizon=4, batch_size=2, min_psnr=28., max_mae=8.):
    dataset_path, output = latest_path(dataset_path), Path(output)
    runs = [latest_path(run) for run in runs]
    require(1 <= horizon <= 128 and 1 <= batch_size <= 128, 'Horizon and batch size must be 1..128')
    require(math.isfinite(min_psnr) and math.isfinite(max_mae) and min_psnr > 0 and max_mae > 0,
            'Image quality limits must be finite and positive')
    require(not output.resolve().is_relative_to(dataset_path.resolve()), 'Audit output must be outside the dataset')
    require(all(not output.resolve().is_relative_to(Path(r).resolve()) for r in runs), 'Audit output must be outside source recordings')
    provenance = json.loads((dataset_path/'provenance.json').read_text())
    info = json.loads((dataset_path/'meta/info.json').read_text())
    require(info['codebase_version'] == 'v3.0', 'Expected official LeRobot v3.0 metadata')
    require(provenance['joint_names'] == ARM and not provenance['gripper_included']
            and provenance['action_space'] == 'absolute_joint_position' and provenance['units'] == 'rad',
            'Unexpected action definition')
    require(info['features']['action']['names'] == ARM and info['features']['observation.state']['names'] == ARM,
            'Metadata joint order differs from panda_joint1..7')
    sources = {r['manifest']['source_group_id']: r for r in map(read_recording, runs)}
    require(len(sources) == len(runs), 'Duplicate original recording')
    ordered_sources = []
    for saved in provenance['source_runs']:
        require(saved['source_group_id'] in sources, 'Missing matching source run; repeat --run in any order')
        rec = sources[saved['source_group_id']]
        require(rec['manifest'] == {k: saved[k] for k in rec['manifest']}, 'Source files changed after export')
        ordered_sources.append(rec)
    require(len(sources) == len(ordered_sources), 'An unrelated source run was supplied')
    fps, rows, episodes = provenance['fps'], provenance['rows'], provenance['episodes']
    parquet_rows = [r for path in sorted((dataset_path/'data').rglob('*.parquet')) for r in pq.read_table(path).to_pylist()]
    parquet_rows.sort(key=lambda r: r['index'])
    require(len(parquet_rows) == len(rows), 'Parquet frame count mismatch')
    offsets = [j/fps for j in range(horizon)]
    dataset = LeRobotDataset(repo_id='course/panda-pick', root=dataset_path, video_backend='pyav',
                            delta_timestamps={k: offsets for k in ['action', 'source.grid_index', 'source.run_index']})
    require(len(dataset) == len(rows) == info['total_frames'], 'Frame counts disagree')
    require(dataset.num_episodes == len(episodes), 'Episode counts disagree')
    require(fps == dataset.fps, 'FPS disagreement')
    # Decode MP4 streams independently, retaining presentation timestamps.
    videos = {}
    for path in sorted((dataset_path/'videos').rglob('*.mp4')):
        with av.open(str(path)) as container:
            frames = [(float(f.pts*f.time_base), f.to_ndarray(format='rgb24')) for f in container.decode(video=0)]
        require(bool(frames), 'Empty video')
        videos[path.relative_to(dataset_path).as_posix()] = frames
    require(bool(videos), 'No MP4 video found')
    original_values, quality, boundaries = [], [], []
    for ep in episodes:
        metadata = dataset.meta.episodes[ep['episode_index']]
        lo, hi = ep['dataset_from_index'], ep['dataset_to_index']
        require(lo == int(metadata['dataset_from_index']) and hi == int(metadata['dataset_to_index']), 'Episode bounds differ')
        require(hi > lo, 'Empty episode')
        for i in range(lo, hi):
            r = rows[i]
            require(r['episode_index'] == ep['episode_index'] and r['run_index'] == ep['run_index'], 'Mixed source runs within episode')
            require(r['grid_index'] == ep['source_grid_start'] + i-lo, 'Missing time was compressed within episode')
            require(abs(r['timestamp']-(i-lo)/fps) < 1e-9, 'Nonuniform local timestamp')
        if hi < len(rows):
            boundaries.append(dict(last_index=hi-1, next_index=hi, episode=ep['episode_index'],
                                   next_episode=rows[hi]['episode_index']))
    # Validate mapping independently of the exporter: direct original rows and timestamp searches.
    for i, row in enumerate(rows):
        rec = ordered_sources[row['run_index']]
        t = rec['stamps'][0] + row['grid_index']/fps
        require(row['index'] == i and abs(row['grid_stamp_s']-t) < 1e-9, 'Grid time/index mismatch')
        ii = int(np.searchsorted([r['stamp'] for r in rec['frames']], t, side='right'))-1
        si = int(np.searchsorted([r['stamp'] for r in rec['states']], t, side='right'))-1
        ai = int(np.searchsorted([r['stamp'] for r in rec['actions']], t, side='left'))
        require(ii >= 0 and si >= 0 and ai < len(rec['actions']), 'Out-of-range source selection')
        image, state, action = rec['frames'][ii], rec['states'][si], rec['actions'][ai]
        require(image['path'] == row['rgb'] and image['sha256'] == row['rgb_sha256'] and image['index'] == row['rgb_index'], 'RGB correspondence mismatch')
        require(state['line'] == row['state_line'] and action['line'] == row['action_line'], 'Non-causal/incorrect source selection')
        for key, actual in [('rgb_stamp_s', image['stamp']), ('state_stamp_s', state['stamp']), ('action_stamp_s', action['stamp'])]:
            require(row[key] == actual, f'Original timestamp mismatch: {key}')
        for key in ['grid_stamp_s', 'rgb_stamp_s', 'state_stamp_s', 'action_stamp_s']:
            require(parquet_rows[i]['source.'+key] == row[key], f'Float64 Parquet timestamp lost precision: {key}')
        require(0 <= t-image['stamp'] <= provenance['max_image_age']+1e-9, 'RGB age exceeds limit')
        require(0 <= t-state['stamp'] <= provenance['max_gap']+1e-9, 'State age exceeds limit')
        require(0 <= action['stamp']-t <= provenance['max_gap']+1e-9, 'Command lead exceeds limit')
        require(row['state'] == state['values'] and row['action'] == action['values'], 'Sidecar values differ from source')
        original_values.append((state['values'], action['values']))
    # A true DataLoader performs all sample fetching/collation; no mock batches.
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0, drop_last=False)
    first_batch = None
    shown = {}
    selected = {0, len(rows)//2, len(rows)-1}
    state_error = action_error = 0.
    sample_count = batch_count = padded_rows = 0
    for batch in loader:
        batch_count += 1
        if first_batch is None: first_batch = batch_summary(batch)
        b = len(batch['index'])
        require(tuple(batch['action'].shape) == (b, horizon, 7), 'Incorrect action batch shape')
        require(tuple(batch['observation.state'].shape) == (b, 7), 'Incorrect state batch shape')
        require(tuple(batch['action_is_pad'].shape) == (b, horizon), 'Incorrect padding mask shape')
        for k, global_index in enumerate(batch['index'].tolist()):
            i = int(global_index); row = rows[i]; ep = episodes[row['episode_index']]
            require(int(batch['episode_index'][k]) == ep['episode_index'], 'Wrong episode index')
            require(int(batch['frame_index'][k]) == row['frame_index'], 'Wrong frame index')
            require(abs(float(batch['timestamp'][k])-row['timestamp']) < 1e-4, 'Local timestamp mismatch')
            require(batch['task'][k] == provenance['source_runs'][row['run_index']]['instruction'], 'Task mismatch')
            state_error = max(state_error, float(np.max(np.abs(batch['observation.state'][k].numpy()-original_values[i][0]))))
            for j in range(horizon):
                expected_index = min(i+j, ep['dataset_to_index']-1)
                expected = rows[expected_index]
                is_pad = i+j >= ep['dataset_to_index']
                require(bool(batch['action_is_pad'][k, j]) == is_pad, 'Incorrect action padding')
                require(int(batch['source.grid_index'].reshape(b, horizon)[k, j]) == expected['grid_index'], 'Chunk crossed a gap/episode boundary')
                require(int(batch['source.run_index'].reshape(b, horizon)[k, j]) == row['run_index'], 'Chunk crossed a source-run boundary')
                action_error = max(action_error, float(np.max(np.abs(batch['action'][k, j].numpy()-original_values[expected_index][1]))))
                padded_rows += int(is_pad)
            for key in ['grid_stamp_s', 'rgb_stamp_s', 'state_stamp_s', 'action_stamp_s', 'rgb_index', 'state_line', 'action_line']:
                expected = float(np.float32(row[key])) if key.endswith('_s') else row[key]
                require(batch['source.'+key][k].item() == expected, f'Loader provenance mismatch: {key}')
            decoded = batch[IMAGE_KEY][k].permute(1, 2, 0).numpy()
            require(decoded.dtype == np.float32 and 0 <= decoded.min() <= decoded.max() <= 1, 'Unexpected RGB tensor range/dtype')
            decoded_u8 = np.rint(decoded*255).astype(np.uint8)
            meta = dataset.meta.episodes[row['episode_index']]
            path = dataset.meta.get_video_file_path(row['episode_index'], IMAGE_KEY).as_posix()
            frames = videos[path]
            expected_pts = float(meta[f'videos/{IMAGE_KEY}/from_timestamp']) + row['timestamp']
            frame_no = min(range(len(frames)), key=lambda n: abs(frames[n][0]-expected_pts))
            pts, independent = frames[frame_no]
            require(abs(pts-expected_pts) < 1e-4, 'MP4 PTS does not match episode metadata')
            require(np.max(np.abs(decoded_u8.astype(int)-independent.astype(int))) <= 1, 'Loader decoded a different MP4 frame')
            with Image.open(ordered_sources[row['run_index']]['run']/row['rgb']) as im:
                original = np.array(im.convert('RGB'))
            require(original.shape == decoded_u8.shape, 'RGB dimensions changed')
            diff = decoded_u8.astype(float)-original.astype(float)
            mae = float(np.abs(diff).mean()); mse = float(np.square(diff).mean())
            psnr = 10*math.log10(255**2/mse) if mse else 999.
            require(mae <= max_mae and psnr >= min_psnr, f'RGB quality below limit at dataset index {i}: MAE={mae:.3f}, PSNR={psnr:.3f}')
            quality.append(dict(index=i, rgb=row['rgb'], mp4_pts_s=pts, mae=mae, psnr_db=psnr))
            if i in selected: shown[i] = (original, decoded_u8, row, psnr)
            sample_count += 1
    require(sample_count == len(rows), 'DataLoader did not visit every frame')
    require(state_error <= 1e-6 and action_error <= 1e-6, 'Joint value error exceeds float32 tolerance')
    # Capture an explicit boundary batch, including the next episode when available.
    end = episodes[0]['dataset_to_index']
    boundary_indices = [max(0, end-2), end if end < len(rows) else end-1]
    boundary_batch = next(iter(DataLoader(dataset, batch_size=2, sampler=boundary_indices, num_workers=0)))
    boundary_sample = batch_summary(boundary_batch)
    candidates = [i for i,r in enumerate(rows) if i+horizon <= episodes[r['episode_index']]['dataset_to_index']]
    motion_index = max(candidates, key=lambda i: float(np.linalg.norm(np.subtract(original_values[i+horizon-1][1], original_values[i][1])))) if candidates else 0
    motion_batch = next(iter(DataLoader(dataset, batch_size=batch_size,
                                       sampler=range(motion_index, min(len(rows), motion_index+batch_size)), num_workers=0)))
    motion_sample = batch_summary(motion_batch)
    report = dict(status='PASS', versions=versions(), device='cpu', cuda_build=torch.version.cuda,
                  fps=fps, horizon=horizon, delta_timestamps_s=offsets, batch_size=batch_size,
                  frames=sample_count, episodes=len(episodes), source_runs=len(ordered_sources), batches=batch_count,
                  rgb_batch_shape=first_batch['rgb_shape'], action_batch_shape=first_batch['action_shape'],
                  state_batch_shape=[len(first_batch['index']), 7], mask_batch_shape=[len(first_batch['index']), horizon],
                  padding_key='action_is_pad', padding_semantics='True = repeated final action, exclude from loss; valid_mask = ~action_is_pad',
                  padded_action_rows=padded_rows, boundary_checks=boundaries,
                  max_state_error_rad=state_error, max_action_error_rad=action_error,
                  original_timestamps='Exact float64 in Parquet/provenance.json; official tensor conversion uses float32',
                  image_quality=dict(min_psnr_db=min(q['psnr_db'] for q in quality), max_mae=max(q['mae'] for q in quality),
                                     required_min_psnr_db=min_psnr, allowed_max_mae=max_mae,
                                     independent_mp4_pts_and_decode='PASS', original_hashes='PASS'),
                  rejected_grid_points=sum(len(s['rejected_grid_points']) for s in provenance['source_runs']))
    output=new_dir(output)
    for name, value in [('audit.json', report), ('batch.json', first_batch), ('motion_batch.json', motion_sample), ('boundary_batch.json', boundary_sample), ('image_quality.json', quality)]:
        (output/name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    make_figures(output, shown, motion_sample, boundary_sample)
    print(f"AUDIT PASS | CPU | frames={sample_count} episodes={len(episodes)} batches={batch_count}")
    print(f"RGB {report['rgb_batch_shape']} | state {report['state_batch_shape']} | action {report['action_batch_shape']}")
    print(f"action_is_pad {report['mask_batch_shape']} | True=padding | valid_mask=~action_is_pad")
    print(f"TASK {first_batch['task'][0]}")
    print(f"MOTION index={motion_index} action[0] (rad):\n{np.array2string(np.asarray(motion_sample['action'][0]), precision=4, suppress_small=True)}")
    print(f"BOUNDARY indices={boundary_indices} mask={boundary_sample['action_is_pad']} | no cross-episode action")
    print(f"JOINT max error state={state_error:.3g} action={action_error:.3g} rad")
    print(f"RGB min PSNR={report['image_quality']['min_psnr_db']:.2f} dB max MAE={report['image_quality']['max_mae']:.3f}/255 | MP4 PTS match")
    print(f"OUTPUT audit.json batch.json motion_batch.json boundary_batch.json image_quality.json rgb_comparison.png action_chunk_mask.png")
    return report


def make_figures(output, shown, batch, boundary):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(shown), 3, figsize=(12, 3.3*len(shown)), squeeze=False)
    for line, (index, (original, decoded, row, psnr)) in enumerate(sorted(shown.items())):
        difference = np.abs(original.astype(float)-decoded.astype(float)).mean(axis=2)
        for ax in axes[line]: ax.axis('off')
        axes[line, 0].imshow(original); axes[line, 0].set_title(f"Original {Path(row['rgb']).name} | t={row['rgb_stamp_s']:.3f}s")
        axes[line, 1].imshow(decoded); axes[line, 1].set_title(f"DataLoader index {index} | grid={row['grid_stamp_s']:.3f}s")
        heat = axes[line, 2].imshow(difference, cmap='inferno', vmin=0, vmax=30)
        axes[line, 2].set_title(f"Mean absolute RGB error | PSNR {psnr:.2f} dB")
        fig.colorbar(heat, ax=axes[line, 2], fraction=.045)
    fig.suptitle('Actual source RGB / official LeRobot DataLoader / compression error', fontsize=14)
    fig.tight_layout(); fig.savefig(output/'rgb_comparison.png', dpi=140); plt.close(fig)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), gridspec_kw={'width_ratios':[5, 1.3]})
    for line, sample in enumerate([batch, boundary]):
        values=np.asarray(sample['action'][0]); pad=np.asarray(sample['action_is_pad'][0]);h=len(values)
        ax=axes[line, 0];ax.axis('off')
        table=ax.table(cellText=[[f'{v:.4f}' for v in row] for row in values],
                       colLabels=[f'joint{j}' for j in range(1,8)], rowLabels=[f'+{j} step' for j in range(h)], loc='center')
        table.auto_set_font_size(False);table.set_fontsize(11);table.scale(1,1.7)
        for j, padded in enumerate(pad):
            if padded:
                for col in range(7):table[(j+1,col)].set_facecolor('#ffe4ce')
        ax.set_title(f"Actual DataLoader action [{h}, 7] | index={sample['index'][0]}, episode={sample['episode_index'][0]}\nAbsolute joint targets [rad]",fontsize=12)
        axes[line,1].imshow(np.stack([pad,~pad],axis=1),vmin=0,vmax=1,cmap='Blues',aspect='auto')
        axes[line,1].set(xticks=[0,1],xticklabels=['is_pad','valid'],yticks=range(h),title='True = 1')
        for j in range(h):
            for col,v in enumerate([pad[j],not pad[j]]):axes[line,1].text(col,j,str(int(v)),ha='center',va='center',color='white' if v else 'black',fontsize=14)
    fig.suptitle(f"Batch action shape {batch['action_shape']} | boundary padding repeats this episode's final action",fontsize=14)
    fig.tight_layout();fig.savefig(output/'action_chunk_mask.png',dpi=140);plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset',type=Path,required=True);p.add_argument('--run',type=Path,action='append',required=True)
    p.add_argument('--horizon',type=int,default=4);p.add_argument('--batch-size',type=int,default=2)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--min-psnr',type=float,default=28.);p.add_argument('--max-mae',type=float,default=8.)
    a=p.parse_args();inspect(a.dataset,a.run,a.output,a.horizon,a.batch_size,a.min_psnr,a.max_mae)


if __name__=='__main__':
    main()
