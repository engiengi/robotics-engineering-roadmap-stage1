"""Open two captured RGB/Depth results with shared, labeled color scales."""
import argparse
import json
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('folders', nargs=2, type=Path)
args = p.parse_args()
fig = plt.figure(figsize=(13, 9), layout="constrained")
grid = fig.add_gridspec(4, 3, width_ratios=[1, 1, .035], height_ratios=[1, 1, 1, .12])
axs = np.array([[fig.add_subplot(grid[row, col]) for col in range(2)] for row in range(3)])
for j, folder in enumerate(args.folders):
    folder = latest_path(folder)
    frames = sorted(folder.glob('frame_*_depth.npy'))
    if not frames:
        p.error(f'No captured Depth in {folder}. Complete RGB-D capture before comparing.')
    stem = frames[-1].name.removesuffix('_depth.npy')
    rgb_path = folder / (stem + '_rgb.png')
    if not rgb_path.is_file():
        p.error(f'Matching RGB is missing: {rgb_path}')
    rgb = np.asarray(Image.open(rgb_path).convert('RGB'))
    gray = rgb @ np.array([.2126, .7152, .0722])
    depth = np.load(folder / (stem + '_depth.npy'))
    axs[0, j].imshow(rgb)
    conditions = [f'{rgb.shape[1]} x {rgb.shape[0]} px']
    optics = ''
    state_path = folder / 'scene_state.json'
    if state_path.is_file():
        scene = json.loads(state_path.read_text()).get('scene', {})
        focal = scene.get('focal_length_mm')
        sensor = scene.get('horizontal_aperture_mm')
        if focal is not None and sensor is not None:
            optics = f'f = {focal:g} mm | sensor width = {sensor:g} mm\n'
        if scene.get('light_intensity') is not None:
            conditions.append(f"Light intensity = {scene['light_intensity']:g}")
    axs[0, j].set_title(folder.name + '\n' + optics + ' | '.join(conditions), fontsize=10)
    gray_plot = axs[1, j].imshow(gray, cmap='gray', vmin=0, vmax=255)
    axs[1, j].set_title('Gray: luminance from RGB')
    depth_plot = axs[2, j].imshow(np.ma.masked_invalid(depth), vmin=.05, vmax=1.5, cmap='viridis')
    axs[2, j].set_title('Depth: optical Z [m]')
    for ax in axs[:, j]:
        ax.set_axis_off()
fig.colorbar(gray_plot, cax=fig.add_subplot(grid[1, 2]), label='Gray intensity [0..255]')
fig.colorbar(depth_plot, cax=fig.add_subplot(grid[2, 2]), label='Optical Z [m]', extend='both')
from matplotlib.widgets import Button
button_axis = fig.add_subplot(grid[3, 0])
button = Button(button_axis, 'Save comparison')
status_axis = fig.add_subplot(grid[3, 1:]);status_axis.set_axis_off()
status = status_axis.text(0, .5, 'Save creates a new run folder.', va='center', fontsize=9)
def save_comparison(event):
    output = new_dir(Path(__file__).resolve().parents[1] / 'results/comparisons/comparison')
    status.set_text('Saved: results/comparisons/' + output.name)
    fig.canvas.draw()
    fig.savefig(output / 'comparison.png', dpi=160)
    (output / 'conditions.json').write_text(json.dumps({'inputs': [str(latest_path(p)) for p in args.folders]}, indent=2))
button.on_clicked(save_comparison)
plt.show()
