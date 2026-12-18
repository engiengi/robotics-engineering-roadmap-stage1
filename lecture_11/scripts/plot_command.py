"""Show the measured target/feedback trace from the direct joint exercise."""
import argparse,json
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('result',type=Path);a=p.parse_args();a.result=latest_path(a.result)
d=json.loads(a.result.read_text());rows=d['trace'];t=np.array([r['stamp'] for r in rows]);t-=t[0];j=d['joint']-1
fig,axs=plt.subplots(2,1,figsize=(10,7),sharex=True)
command=np.array([r['target'][j] for r in rows]);actual=np.array([r['actual'][j] for r in rows])
delta=d['outbound_target'][j]-d['initial'][j]
axs[0].plot(t,command,ls='--',label='Command (dashed)')
axs[0].plot(t,actual,ls='-',marker='o',markersize=3,markevery=max(1,len(t)//24),label='Actual (solid, circles)')
axs[0].legend();axs[0].set(ylabel='Position [rad]',title=f"Joint {j+1}: delta {delta:+.2f} rad | one-way move {d['move_time']:g} s")
axs[1].plot(t,actual-command,label='Actual - Command');axs[1].axhline(0,color='gray',ls='--',label='Zero error');axs[1].legend();axs[1].set(xlabel='Simulation time [s]',ylabel='Tracking error [rad]');fig.tight_layout();fig.savefig(new_file(a.result.with_suffix('.png')));plt.show()
