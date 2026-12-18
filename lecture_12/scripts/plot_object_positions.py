"""Plot the three saved RGB-D observations in the robot base frame."""
import argparse
import json
import sys
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from geometry import deproject, sample_depth, transform_point

OBJECTS = [('a red block', '빨간 블록', '#cd3c32'),
           ('a cup', '컵', '#7352ac'), ('a bottle', '병', '#00806b')]


def calculate(folder):
    frame = json.loads((folder / 'frame.json').read_text())
    detections = json.loads((folder / 'grounding.json').read_text())
    depth = np.load(folder / 'depth.npy')
    assert depth.shape == (frame['height'], frame['width'])
    assert frame['stamp_ns'] == frame['depth_stamp_ns'] == frame['base_from_camera']['stamp_ns']
    tf = frame['base_from_camera']
    rows = []
    for number, (label, name, color) in enumerate(OBJECTS, 1):
        matches = [b for b in detections['boxes'] if b['label'] == label]
        if len(matches) != 1:
            raise ValueError(f'Expected one {label} in the supplied frame')
        box = matches[0]
        x1, y1, x2, y2 = box['xyxy']
        u, v = round((x1 + x2) / 2), round((y1 + y2) / 2)
        z, valid = sample_depth(depth, u, v, radius=1)
        camera = deproject(u, v, z, frame['k'])
        base = transform_point(camera, tf['translation'], tf['quaternion_xyzw'])
        rows.append(dict(number=number, label=label, name=name, color=color,
                         box_xyxy=box['xyxy'], pixel_uv=[u, v], valid_depth_pixels=valid,
                         optical_z_m=z, camera_xyz_m=camera.tolist(), base_xyz_m=base.tolist()))
    return dict(stamp_ns=frame['stamp_ns'], frame_id='panda_link0', units='m',
                base_origin=[0, 0, 0], point_definition='Observed surface at each detection box center; not an object center or grasp pose',
                objects=rows)


def draw(folder, output, report):
    available = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams.update({'font.family': 'Noto Sans CJK JP' if 'Noto Sans CJK JP' in available else 'DejaVu Sans',
                         'axes.unicode_minus': False, 'font.size': 18, 'figure.facecolor': 'white'})
    rows = report['objects']
    fig = plt.figure(figsize=(9, 7.2))
    ax = fig.add_axes([.01, .28, .98, .75], projection='3d')
    ax.view_init(elev=27, azim=-57)
    ax.set(xlim=(-.07, .63), ylim=(-.22, .22), zlim=(0, .20),
           xlabel='X [m]', ylabel='Y [m]', zlabel='Z [m]')
    ax.set_xticks([0, .3, .6]); ax.set_yticks([-.2, 0, .2]); ax.set_zticks([0, .1, .2])
    ax.tick_params(labelsize=14, pad=0)
    ax.xaxis.labelpad=15; ax.yaxis.labelpad=12
    ax.set_box_aspect((.70, .44, .20))
    ax.scatter(0, 0, 0, marker='*', s=230, c='#152b46', depthshade=False)
    ax.text(-.06, -.15, .065, 'O · 베이스', fontsize=19, color='#152b46')
    for vector, label in [((.16, 0, 0), '+X'), ((0, .13, 0), '+Y'), ((0, 0, .13), '+Z')]:
        ax.quiver(0, 0, 0, *vector, color='#152b46', linewidth=2, arrow_length_ratio=.15)
        ax.text(*(np.array(vector) + [0, 0, .007]), label, fontsize=15, color='#152b46')
    for row in rows:
        x, y, z = row['base_xyz_m']
        ax.scatter(x, y, z, s=150, c=row['color'], edgecolors='white', depthshade=False)
        ax.plot([x, x], [y, y], [0, z], '--', color=row['color'], linewidth=1.5)
        ax.text(x, y, z+.02, str(row['number']), color=row['color'], fontsize=24, weight='bold')
    fig.text(.06, .28, '★ 베이스 O = (0, 0, 0) · panda_link0', fontsize=20, weight='bold', color='#152b46')
    for i, row in enumerate(rows):
        xyz=', '.join(f'{x:.3f}' for x in row['base_xyz_m'])
        fig.text(.06, .205-i*.077, f"{row['number']} {row['name']}  ({xyz}) m", color=row['color'], fontsize=21, weight='bold')
    fig.savefig(output/'object_positions.png', dpi=160); plt.close(fig)

    rgb=plt.imread(folder/'rgb.png')
    fig=plt.figure(figsize=(8,6));ax=fig.add_axes([0,0,1,1]);ax.imshow(rgb)
    offsets={1:(395,410),2:(395,65),3:(85,295)}
    for row in rows:
        x1,y1,x2,y2=row['box_xyxy'];u,v=row['pixel_uv']
        ax.add_patch(plt.Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=row['color'],linewidth=2.5))
        ax.scatter(u,v,marker='+',s=120,c='white',linewidths=4)
        ax.scatter(u,v,marker='+',s=120,c=row['color'],linewidths=2)
        ax.annotate(f"{row['number']} {row['name']}",(u,v),xytext=offsets[row['number']],fontsize=20,weight='bold',color=row['color'],
                    bbox={'facecolor':'white','edgecolor':row['color'],'pad':4},
                    arrowprops={'arrowstyle':'-','color':row['color'],'lw':1.8})
    ax.set_xlim(-.5,639.5);ax.set_ylim(479.5,-.5);ax.axis('off')
    fig.savefig(output/'object_detections.png',dpi=160);plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=ROOT/'samples/vision_frame')
    p.add_argument('--output',type=Path,default=ROOT/'results/images/object_positions')
    args=p.parse_args();report=calculate(args.input)
    args.output=new_dir(args.output)
    draw(args.input,args.output,report)
    (args.output/'object_positions.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    for row in report['objects']:
        print(row['number'],row['name'],'pixel',row['pixel_uv'],'Base XYZ [m]',[round(x,4) for x in row['base_xyz_m']])
    print('Base origin: panda_link0 = (0, 0, 0) m; points are observed surfaces.')


if __name__=='__main__': main()
