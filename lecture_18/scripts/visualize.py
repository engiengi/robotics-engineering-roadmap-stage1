"""Plot saved numerical experiments or inspect a recorded joint-space Episode."""
import argparse
import json
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(kind, inputs, output, joint=4):
    output=new_file(output)
    data = [json.loads(latest_path(path).read_text()) for path in inputs]
    if kind == 'attention':
        fig, ax = plt.subplots(figsize=(8, 5))
        width = .8 / len(data)
        for i, row in enumerate(data):
            x = [j - .4 + width * (i + .5) for j in range(2)]
            bars = ax.bar(x, row['weights'], width, label=f'T={row["temperature"]:g}', hatch=['//','..','xx','\\\\'][i%4], edgecolor='#333', linewidth=.6)
            ax.bar_label(bars, fmt='%.3f', padding=3)
        ax.set(xticks=[0, 1], xticklabels=['Key 1', 'Key 2'], ylim=(0, 1), ylabel='Attention weight',
               title='Same query and keys; different score temperature')
        ax.legend()
    elif kind == 'learning':
        fig, axes = plt.subplots(1, 2, figsize=(12, 5))
        for i,row in enumerate(data):
            steps = [r['step'] for r in row['history']]
            label = f'learning rate={row["learning_rate"]:g}'
            style=dict(ls=['-','--','-.',':'][i%4],marker=['o','s','^','x'][i%4],markersize=4)
            axes[0].plot(steps, [r['w'] for r in row['history']], label=label, **style)
            axes[1].semilogy(steps, [max(r['loss'], 1e-16) for r in row['history']], label=label, **style)
        axes[0].axhline(3, color='black', linestyle='--', label='Target weight w=3')
        axes[0].set(xlabel='Update step', ylabel='Weight w', title='y=2w, target=6')
        axes[1].set(xlabel='Update step', ylabel='Loss (log scale)', title='Loss = (2w - 6)^2 / 2')
        for ax in axes:
            ax.grid(alpha=.25)
            ax.legend(fontsize=8)
    elif kind == 'actions':
        fig, axes = plt.subplots(1, len(data), figsize=(6 * len(data), 4), squeeze=False, sharey=True)
        for ax, row in zip(axes[0], data):
            width = 8 / row['bins']
            for i in range(row['bins']):
                ax.axvspan(-4 + i*width, -4 + (i+1)*width, color='#bfd6e8' if i%2 else '#edf4fa', alpha=.6)
            ax.scatter([row['input_cm']], [.65], marker='v', s=90, label=f'Input {row["input_cm"]:g} cm', color='#222222')
            ax.scatter([row['restored_cm']], [.35], marker='o', s=65, label=f'Restored {row["restored_cm"]:g} cm', color='#de7d18')
            ax.plot([row['input_cm'], row['restored_cm']], [.65, .35], '--', color='#777777')
            ax.set(xlim=(-4, 4), ylim=(0, 1), yticks=[], xlabel='Action value [cm]',
                   title=f'{row["bins"]} bins | absolute error {row["error_cm"]:.3f} cm')
            ax.legend(loc='lower center')
    else:
        if len(inputs) != 1:
            raise ValueError('Episode view takes exactly one episode.json')
        episode = data[0]
        rows = episode['samples']
        if not rows or not 1 <= joint <= len(episode['joint_names']):
            raise ValueError('Choose an existing joint and a nonempty Episode')
        fig = plt.figure(figsize=(12, 10), constrained_layout=True)
        grid = fig.add_gridspec(3, 3, height_ratios=[1, 1, .8])
        origin = rows[0]['rgb_stamp_s']
        indices = sorted(set([0, len(rows)//2, len(rows)-1]))
        for col, index in enumerate(indices):
            row = rows[index]
            ax = fig.add_subplot(grid[0, col])
            ax.imshow(plt.imread(inputs[0].parent / row['rgb']))
            ax.set_title(f'Sample {index} | RGB t={row["rgb_stamp_s"]-origin:.3f} s', fontsize=10)
            ax.axis('off')
        ax = fig.add_subplot(grid[1, :])
        t = [r['rgb_stamp_s']-origin for r in rows]
        ax.plot(t, [r['state'][joint-1] for r in rows], '.-', label='Measured state at/before RGB')
        ax.plot(t, [r['action'][joint-1] for r in rows], 'x--', label='Command at/after RGB')
        ax.set(xlabel='RGB time from first aligned sample [s]', ylabel='Joint position [rad]',
               title=f'{episode["joint_names"][joint-1]} | values paired with each RGB')
        ax.grid(alpha=.25)
        ax.legend()
        gap = fig.add_subplot(grid[2, :])
        gap.plot(t, [r['state_age_s']*1000 for r in rows], '.-', label='RGB time - state time')
        gap.plot(t, [r['action_lead_s']*1000 for r in rows], 'x--', label='Command time - RGB time')
        gap.set(xlabel='RGB time from first aligned sample [s]', ylabel='Time gap [ms]', title='Time alignment, not joint tracking error')
        gap.grid(alpha=.25)
        gap.legend()
        fig.suptitle(f'Recorded RGB / joint Episode | {len(rows)} samples | gripper included: {episode["gripper_included"]}', fontsize=13)
    if kind != 'episode':
        fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160)
    plt.close(fig)
    print(f'Saved plot: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['attention', 'learning', 'actions', 'episode'])
    parser.add_argument('--inputs', type=Path, nargs='+', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--joint', type=int, default=4, help='One-based joint index for Episode view')
    args = parser.parse_args()
    plot(args.kind, args.inputs, args.output, args.joint)
