"""Plot recorded, software-biased and corrected IMU signals from experiment CSVs."""
import argparse
import csv
import json
from pathlib import Path
from output_paths import new_file, latest_path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(results, output):
    fig, axes = plt.subplots(3, len(results), figsize=(6 * len(results), 10), squeeze=False, sharey='row')
    colors = {'original': '#222222', 'biased': '#df7b19', 'corrected': '#188050'}
    labels = {'original': 'Original recording', 'biased': 'Software bias + noise', 'corrected': 'Rest-mean correction'}
    for column, folder in enumerate(results):
        folder=latest_path(folder)
        summary = json.loads((folder / 'summary.json').read_text())
        with (folder / 'integration.csv').open(newline='') as f:
            rows = [{key: float(value) for key, value in row.items()} for row in csv.DictReader(f)]
        if not rows:
            raise ValueError(f'No samples: {folder / "integration.csv"}')
        time = [row['time_s'] for row in rows]
        for name in colors:
            for row_index, field in enumerate([f'{name}_rad_s', f'{name}_angle_deg']):
                axes[row_index, column].plot(time, [row[field] for row in rows],
                                            color=colors[name], label=labels[name],
                                            linestyle={'original':':','biased':'-','corrected':'--'}[name], linewidth=1.5)
            axes[2, column].plot(time, [row[f'{name}_angle_deg'] - row['original_angle_deg'] for row in rows],
                                 color=colors[name], label=labels[name],
                                 linestyle={'original':':','biased':'-','corrected':'--'}[name], linewidth=1.5)
        title = (f'Added bias: {summary["injected_bias_rad_s"]:g} rad/s\n'
                 f'Noise std: {summary["noise_std_rad_s"]:g} rad/s | rest: {summary["calibration_s"]:g} s')
        axes[0, column].set_title(title)
        for row_index, ylabel in enumerate(['Z angular velocity [rad/s]', 'Integrated yaw [deg]', 'Angle difference from original [deg]']):
            ax = axes[row_index, column]
            ax.axvspan(0, summary['calibration_s'], color='#769abb', alpha=.15, hatch='//', label='Rest calibration interval')
            ax.set(xlabel='Time from first sample [s]', ylabel=ylabel)
            ax.grid(alpha=.25)
        axes[0, column].legend(fontsize=8, loc='best')
        axes[2, column].text(.03, .96,
            f'Final difference\nBefore: {summary["uncorrected_error_deg"]:+.3f} deg\n'
            f'After: {summary["corrected_error_deg"]:+.3f} deg',
            transform=axes[2, column].transAxes, va='top', fontsize=9,
            bbox={'facecolor': 'white', 'alpha': .85, 'edgecolor': '#dddddd'})
    fig.suptitle('Recorded ROS IMU with software-injected bias / noise', fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, .96))
    output=new_file(output)
    fig.savefig(output, dpi=160)
    plt.close(fig)
    print(f'Saved plot: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, nargs='+', required=True, help='Folders containing integration.csv and summary.json')
    parser.add_argument('--output', type=Path, required=True, help='Output PNG path')
    args = parser.parse_args()
    plot(args.results, args.output)
