#!/usr/bin/env python3
"""Plot measured CSV only, separating reset epochs and arm/gripper units."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

p=argparse.ArgumentParser(); p.add_argument('csv'); p.add_argument('--output',default='data/plots')
a=p.parse_args(); groups=defaultdict(list)
with open(a.csv,newline='') as f:
    for row in csv.DictReader(f): groups[(row['epoch'],row['joint'])].append(row)
if not groups: raise SystemExit('CSV contains no measured samples')
out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
for epoch in sorted({key[0] for key in groups}):
    for category,prefix,unit in [('arm','panda_joint','rad'),('gripper','panda_finger_joint','m')]:
        names=sorted(n for e,n in groups if e==epoch and n.startswith(prefix))
        if not names: continue
        fig,axes=plt.subplots(2,1,figsize=(16,9),sharex=True)
        for name in names:
            rows=groups[(epoch,name)]; origin=float(rows[0]['sim_time_s']); t=[float(r['sim_time_s'])-origin for r in rows]
            for ax,field in zip(axes,['position','velocity']):
                ax.plot(t,[float(r[field]) if r[field] else float('nan') for r in rows],label=name)
        axes[0].set_ylabel(f'Position [{unit}]'); axes[1].set_ylabel(f'Velocity [{unit}/s]'); axes[1].set_xlabel('Simulation time since first sample [s]')
        for ax in axes: ax.grid(alpha=.3); ax.legend(ncol=4)
        fig.suptitle(f'Measured JointState | {category} | epoch {epoch}'); fig.tight_layout()
        fig.savefig(out/f'{category}_state_epoch{epoch}.png',dpi=150); plt.close(fig)
    names=sorted(n for e,n in groups if e==epoch and n.startswith('panda_joint'))
    fig,axes=plt.subplots(4,2,figsize=(16,9),sharex=True)
    for ax,name in zip(axes.flat,names):
        rows=groups[(epoch,name)]; origin=float(rows[0]['sim_time_s']); t=[float(r['sim_time_s'])-origin for r in rows]
        ax.plot(t,[float(r['position']) if r['position'] else float('nan') for r in rows],label='Measured')
        ax.plot(t,[float(r['target_position']) if r['target_position'] else float('nan') for r in rows],label='Command',linestyle='--')
        ax.set_title(name); ax.set_ylabel('rad'); ax.set_xlabel('Simulation time [s]'); ax.grid(alpha=.3); ax.legend()
    axes.flat[-1].set_visible(False); fig.suptitle('Command vs measured joint position'); fig.tight_layout()
    fig.savefig(out/f'tracking_epoch{epoch}.png',dpi=150); plt.close(fig)
