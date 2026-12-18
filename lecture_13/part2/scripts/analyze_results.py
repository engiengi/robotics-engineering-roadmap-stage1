"""Derive every reported number/plot from independently received ROS2 messages."""
import csv,json,math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.integrate import cumulative_trapezoid
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
FIG=ROOT/'results/figures';FIG.mkdir(exist_ok=True)
plt.rcParams.update({'font.size':15,'axes.titlesize':17,'axes.labelsize':15,'legend.fontsize':12,
 'lines.linewidth':2.1,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
COLORS=['#d65145','#24814b','#2868bc']
def read(path):return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
def stamp(m):return m['header']['stamp']['sec']+m['header']['stamp']['nanosec']*1e-9
def xyz(m,key):return [m[key][k] for k in 'xyz']
def axis(ax,x,y,unit,legend=True):
    for i in range(3):ax.plot(x,y[:,i],color=COLORS[i],label='XYZ'[i],linestyle=['-','--','-.'][i])
    ax.set_ylabel(unit);ax.grid(alpha=.22);ax.set_xlabel('Simulation time in case [s]')
    if legend:ax.legend(ncol=3,loc='upper left')
def save(fig,name):
    fig.savefig(FIG/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(FIG/(name+'.svg'),bbox_inches='tight');plt.close(fig)
ros=read(latest_path(ROOT/'results/ros/imu.jsonl'))
extra=ROOT/'results/ros_stationary_retake/imu.jsonl'
if extra.exists():ros+=read(extra)
summary={};datasets={}
for name in ['stationary','yaw','roll']:
    case=latest_path(ROOT/'results'/name);manifest=json.loads((case/'manifest.json').read_text());physics=read(case/'physics.jsonl')
    start=manifest['start_simulation_time'];end=manifest['end_simulation_time']
    msgs=[r for r in ros if start+1e-5<stamp(r['message'])<=end+1e-5]
    # Preserve all received samples, including duplicates; validation must expose them.
    (case/'ros_imu.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in msgs))
    t=np.array([stamp(r['message'])-start for r in msgs]);acc=np.array([xyz(r['message'],'linear_acceleration') for r in msgs]);gyro=np.array([xyz(r['message'],'angular_velocity') for r in msgs])
    q=np.array([[r['message']['orientation'][k] for k in 'xyzw'] for r in msgs])
    pt=np.array([r['simulation_time']-start for r in physics]);pq=np.array([r['ground_truth']['quaternion_wxyz'] for r in physics])[:,[1,2,3,0]]
    gt=Rotation.from_quat(pq).as_euler('xyz');gt[:,2]=np.unwrap(gt[:,2]);gt=np.rad2deg(gt)
    interp_gt=np.column_stack([np.interp(t,pt,gt[:,i]) for i in range(3)])
    integral=np.rad2deg(cumulative_trapezoid(gyro[:,2],t,initial=0))
    dt=np.diff(t);wall=np.array([r['received_wall_ns']*1e-9 for r in msgs]);norm=np.linalg.norm(q,axis=1)
    stat={'ros_samples':len(msgs),'physics_samples':len(physics),'sim_hz':float((len(t)-1)/(t[-1]-t[0])),
      'dt_min_ms':float(dt.min()*1000),'dt_max_ms':float(dt.max()*1000),'dt_mean_ms':float(dt.mean()*1000),
      'nonpositive_dt':int((dt<=0).sum()),'large_gaps_over_50ms':int((dt>.05).sum()),
      'wall_receive_hz':float((len(t)-1)/(wall[-1]-wall[0])),
      'frame_ids':sorted(set(r['message']['header']['frame_id'] for r in msgs)),
      'quaternion_norm_max_error':float(abs(norm-1).max()),
      'covariances_all_zero':all(all(v==0 for v in r['message'][key]) for r in msgs for key in ['orientation_covariance','angular_velocity_covariance','linear_acceleration_covariance']),
      'accel_mean_xyz':acc.mean(axis=0).tolist(),'gyro_mean_xyz':gyro.mean(axis=0).tolist(),
      'real_time_factor':manifest['duration_sim_s']/manifest['wall_duration_s']}
    if name=='stationary':
        ng=np.array([r['imu_no_gravity']['linear_acceleration'] for r in physics]);stat['gravity_false_mean_xyz']=ng.mean(axis=0).tolist();stat['gyro_max_abs']=float(abs(gyro).max())
    if name=='yaw':
        stat.update({'plateau_gyro_z':float(gyro[(t>2.2)&(t<7.8),2].mean()),'integrated_yaw_deg':float(integral[-1]),
          'gt_yaw_delta_deg':float(gt[-1,2]-gt[0,2]),'final_error_deg':float(integral[-1]-(gt[-1,2]-gt[0,2])),
          'max_transient_error_deg':float(abs(integral-(interp_gt[:,2]-gt[0,2])).max())})
    if name=='roll':
        stable=t>5;means=acc[stable].mean(axis=0);roll=float(gt[pt>5,0].mean())
        stat.update({'stable_gt_roll_deg':roll,'stable_accel_xyz':means.tolist(),'stable_accel_norm':float(np.linalg.norm(means)),
          'stable_gyro_max_abs':float(abs(gyro[stable]).max()),'moving_gyro_x':float(gyro[(t>2.2)&(t<3.8),0].mean()),
          'accel_roll_deg':float(np.rad2deg(np.arctan2(means[1],means[2])))})
    summary[name]=stat;datasets[name]=(t,acc,gyro,pt,gt,integral,physics)
    with (case/'measurements.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['case_time_s','ax_m_s2','ay_m_s2','az_m_s2','wx_rad_s','wy_rad_s','wz_rad_s','gt_roll_deg','gt_pitch_deg','gt_yaw_deg','integrated_yaw_deg'])
        w.writerows(np.column_stack([t,acc,gyro,interp_gt,integral]))
    (case/'summary.json').write_text(json.dumps(stat,indent=2))

t,acc,gyro,pt,gt,integ,physics=datasets['stationary']
fig,axes=plt.subplots(1,2,figsize=(11,4));axis(axes[0],t,acc,'Acceleration [m/s²]');axis(axes[1],t,gyro,'Angular velocity [rad/s]')
axes[0].set_ylim(-.8,11.5);axes[1].set_ylim(-.012,.012);fig.tight_layout();save(fig,'stationary_xyz')
fig,ax=plt.subplots(figsize=(10,2.0));ax.plot(pt,[r['imu']['linear_acceleration'][2] for r in physics],label='read_gravity=True',color=COLORS[2]);ax.plot(pt,[r['imu_no_gravity']['linear_acceleration'][2] for r in physics],label='read_gravity=False',color=COLORS[1],linestyle='--');ax.set_ylabel('az [m/s²]');ax.set_xlabel('Simulation time [s]');ax.legend(ncol=2,loc='center right');ax.grid(alpha=.22);save(fig,'gravity_options')
t,acc,gyro,pt,gt,integ,physics=datasets['yaw']
fig,ax=plt.subplots(figsize=(11,3.1));axis(ax,t,gyro,'Gyro [rad/s]');ax.plot(pt,[r['command_angular_velocity'][2] for r in physics],color='#555',linestyle=':',label='Command Z');ax.legend(ncol=4,loc='upper center');ax.set_ylim(-.08,.68);save(fig,'yaw_gyro')
fig,ax=plt.subplots(figsize=(11,3.1));ax.plot(t,integ,color='#2868bc',label='ROS gyro integration');ax.plot(pt,gt[:,2]-gt[0,2],color='#ea963c',linestyle='--',label='PhysX pose GT (unwrapped)');ax.set_xlabel('Simulation time in case [s]');ax.set_ylabel('Delta yaw [deg]');ax.grid(alpha=.22);ax.legend();save(fig,'yaw_integral')
t,acc,gyro,pt,gt,integ,physics=datasets['roll']
fig,axes=plt.subplots(2,1,figsize=(8.3,5.6),sharex=True);axis(axes[0],t,acc,'Accel [m/s²]');axis(axes[1],t,gyro,'Gyro [rad/s]');axes[0].set_xlabel('');axes[0].set_ylim(-.8,11.2);axes[1].set_ylim(-.012,.12);fig.tight_layout();save(fig,'roll_xyz')
(ROOT/'results/summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
