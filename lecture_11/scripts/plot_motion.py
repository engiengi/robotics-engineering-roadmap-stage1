#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args();d=Path(a.directory)
plans={name:json.loads((d/(name+'_response.json')).read_text()) for name in ['baseline','with_obstacle']}
fig,axes=plt.subplots(2,1,figsize=(16,9),sharex=True)
jt=plans['baseline']['trajectory']['joint_trajectory']
t=[x['time_from_start']['sec']+x['time_from_start']['nanosec']*1e-9 for x in jt['points']]
for i,name in enumerate(jt['joint_names']):
    axes[0].plot(t,[x['positions'][i] for x in jt['points']],'.-',label=name)
    axes[1].plot(t,[x['velocities'][i] for x in jt['points']],'.-',label=name)
axes[0].set_ylabel('Position [rad]');axes[1].set_ylabel('Velocity [rad/s]');axes[1].set_xlabel('Trajectory time_from_start [s]')
for ax in axes:ax.legend(ncol=4);ax.grid(alpha=.3)
fig.suptitle('Actual MoveIt trajectory | positions and velocities with time');fig.tight_layout();fig.savefig(d/'trajectory_plot.png',dpi=150);plt.close(fig)
fig,axes=plt.subplots(2,1,figsize=(16,9))
for ax,(name,plan) in zip(axes,plans.items()):
    jt=plan['trajectory']['joint_trajectory'];t=[x['time_from_start']['sec']+x['time_from_start']['nanosec']*1e-9 for x in jt['points']]
    for i,joint in enumerate(jt['joint_names']):ax.plot(t,[x['positions'][i] for x in jt['points']],label=joint)
    ax.set_title(f'{name}: MoveIt code {plan["error_code"]["val"]}, {len(t)} waypoints');ax.set_xlabel('Trajectory time [s]');ax.set_ylabel('rad');ax.legend(ncol=4);ax.grid(alpha=.3)
fig.suptitle('Actual plans before/after scene registration (no claim of obstacle-caused detour)');fig.tight_layout();fig.savefig(d/'collision_comparison.png',dpi=150)
