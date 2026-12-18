"""Real renderer frames with cursors driven by their recorded simulation stamps."""
import json,subprocess
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
plt.rcParams.update({'font.size':13,'axes.spines.top':False,'axes.spines.right':False})
colors=['#d65145','#24814b','#2868bc']
for case in ['yaw','roll']:
    result=latest_path(ROOT/'results'/case)
    capture=ROOT/json.loads((result/'manifest.json').read_text()).get('capture_directory','captures/'+case)
    data=np.genfromtxt(result/'measurements.csv',delimiter=',',names=True)
    frame_map=json.loads((result/'frames.json').read_text())
    # Unmodified frame stream, 15 frames per simulation second.
    subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','15','-i',str(capture/'frame_%04d.png'),
      '-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(ROOT/'videos'/(case+'_actual_10s.mp4'))],check=True)
    fig=plt.figure(figsize=(16,9),dpi=100,facecolor='white')
    imax=fig.add_axes([.015,.20,.50,.61]);imax.axis('off')
    im=imax.imshow(Image.open(capture/frame_map[0]['file']))
    title=fig.text(.035,.92,'',fontsize=24,weight='bold',color='#124f85')
    value=fig.text(.035,.16,'',fontsize=20,color='#124f85')
    fig.text(.035,.08,'Actual Isaac Sim render + received ROS2 /imu\nCalibration jig | 15 fps in simulation time | No injected noise',fontsize=13,color='#555')
    axes=[fig.add_axes([.59,.55,.38,.30]),fig.add_axes([.59,.14,.38,.30])]
    t=data['case_time_s']
    if case=='yaw':
        for i,k in enumerate(['wx_rad_s','wy_rad_s','wz_rad_s']):axes[0].plot(t,data[k],label='XYZ'[i],color=colors[i],ls=['-','--','-'][i])
        axes[0].set_ylabel('Gyro [rad/s]');axes[0].set_ylim(-.06,.66);axes[0].legend(ncol=3)
        axes[1].plot(t,data['integrated_yaw_deg'],label='ROS gyro integral',color='#2868bc')
        axes[1].plot(t,data['gt_yaw_deg']-data['gt_yaw_deg'][0],label='PhysX pose GT',color='#e89a35',ls='--');axes[1].set_ylabel('Delta yaw [deg]');axes[1].legend()
    else:
        for i,k in enumerate(['ax_m_s2','ay_m_s2','az_m_s2']):axes[0].plot(t,data[k],label='XYZ'[i],color=colors[i])
        axes[0].set_ylabel('Acceleration [m/s²]');axes[0].legend(ncol=3);axes[0].set_ylim(-.5,11.4)
        for i,k in enumerate(['wx_rad_s','wy_rad_s','wz_rad_s']):axes[1].plot(t,data[k],label='XYZ'[i],color=colors[i],ls=['-','--','-'][i])
        axes[1].set_ylabel('Gyro [rad/s]');axes[1].set_ylim(-.01,.12);axes[1].legend(ncol=3)
    cursors=[]
    for ax in axes:
        ax.set_xlim(0,10);ax.set_xlabel('Simulation time in case [s]');ax.grid(alpha=.2);cursors.append(ax.axvline(0,color='#8c3bab',lw=2))
    output=ROOT/'videos'/(case+'_synchronized_10s.mp4')
    process=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba','-s','1600x900',
      '-r','15','-i','-','-an','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(output)],stdin=subprocess.PIPE)
    for i,fr in enumerate(frame_map):
        sec=fr['case_time'];im.set_data(Image.open(capture/fr['file']))
        title.set_text(('YAW: stop → rotate → stop' if case=='yaw' else 'ROLL: level → tilt +10° → hold')+f'   |   t={sec:4.2f} s')
        val=np.interp(sec,t,data['gt_yaw_deg'] if case=='yaw' else data['gt_roll_deg'])
        value.set_text(f'Ground-truth {case}: {val:+.2f}°')
        for cursor in cursors:cursor.set_xdata([sec,sec])
        fig.canvas.draw();process.stdin.write(fig.canvas.buffer_rgba())
        if i in [0,74,149]:fig.savefig(ROOT/'captures'/f'{case}_synced_{i:03d}.png',dpi=100)
    process.stdin.close()
    if process.wait()!=0:raise RuntimeError('ffmpeg failed')
    plt.close(fig)
    print(output,flush=True)
