"""Plot actual simulator IMU samples after an editable rotation experiment."""
import argparse,json
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('--case',choices=['stationary','yaw','roll'],default='roll');a=p.parse_args()
root=Path(__file__).resolve().parents[1];folder=latest_path(root/'results'/a.case)
rows=[json.loads(s) for s in (folder/'physics.jsonl').read_text().splitlines()];meta=json.loads((folder/'manifest.json').read_text());t=np.array([r['case_time'] for r in rows]);axis='xyz'.index(meta.get('command_axis','x'));command=np.array([r['command_angular_velocity'] for r in rows])
# Native Isaac sensor returns vectors in the IMU frame.
keys=rows[0]['imu'];gyro=np.array([r['imu']['angular_velocity'] for r in rows]);acc=np.array([r['imu']['linear_acceleration'] for r in rows]);integral=np.r_[0,np.cumsum((gyro[1:,axis]+gyro[:-1,axis])*.5*np.diff(t))]*180/np.pi
fig,axs=plt.subplots(3,1,figsize=(11,9),sharex=True)
for j,label in enumerate('XYZ'):axs[0].plot(t,gyro[:,j],label=label,ls=['-',':','-.'][j]);axs[2].plot(t,acc[:,j],label=label,ls=['-',':','-.'][j])
axs[0].plot(t,command[:,axis],'k--',label='Command');axs[0].set(ylabel='Angular velocity [rad/s]');axs[0].legend()
axs[1].plot(t,integral,label='Integrated '+'XYZ'[axis]);axs[1].axhline(meta.get('command_angle_deg',0),color='g',ls='--',label='Commanded angle');axs[1].legend();axs[1].set(ylabel='Integrated axis angle [deg]')
axs[2].set(ylabel='Acceleration incl. gravity [m/s2]',xlabel='Case time [s]');axs[2].legend()
fig.suptitle(f"IMU rotation | axis {'XYZ'[axis]} | command {meta['command_angle_deg']:g} deg over {meta['command_duration_s']:g} s\n2 s stationary before and after rotation")
fig.tight_layout(rect=[0,0,1,.94]);fig.savefig(new_file(folder/'interactive_case.png'));plt.show()
