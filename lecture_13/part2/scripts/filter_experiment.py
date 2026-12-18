"""Compare bias correction and EMA smoothing on a recorded ROS2 yaw sequence."""
import argparse,csv,json,math,random
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np

def analyze(source,bias=.02,noise=.04,calibration=1.,alphas=(.5,.1),seed=7):
    if not all(math.isfinite(v) for v in [bias,noise,calibration,*alphas]) or noise<0 or calibration<=0 or any(not 0<a<=1 for a in alphas):
        raise ValueError('Use finite parameters, noise >= 0, calibration > 0 and 0 < alpha <= 1')
    rows=[json.loads(s)['message'] for s in latest_path(source).read_text().splitlines() if s.strip()]
    t=np.array([m['header']['stamp']['sec']+m['header']['stamp']['nanosec']*1e-9 for m in rows]);t-=t[0]
    raw=np.array([m['angular_velocity']['z'] for m in rows]);rest=t<=calibration
    if len(t)<5 or np.any(np.diff(t)<=0) or rest.sum()<5 or calibration>=t[-1] or np.max(abs(raw[rest]))>.01:
        raise ValueError('Calibration must use at least five stationary samples at the beginning')
    rng=random.Random(seed);measured=raw+bias+np.array([rng.gauss(0,noise) for _ in t]);estimate=float(measured[rest].mean());corrected=measured-estimate
    moving=np.flatnonzero(abs(raw)>.1)
    if not len(moving):raise ValueError('Recording must contain a rotation')
    onset=int(moving[0]);end=int(moving[-1]);steady=(t>t[onset]+1)&(t<t[end]-.3)
    target=float(np.median(raw[steady]));direction=math.copysign(1,target)
    streams={'original':raw,'injected':measured,'corrected':corrected}
    metrics={};quiet=(t>calibration)&(t<t[onset]-.1)
    if quiet.sum()<3:raise ValueError('Leave stationary samples after calibration for evaluation')
    for alpha in alphas:
        out=np.empty_like(corrected);out[0]=corrected[0]
        for i in range(1,len(out)):out[i]=alpha*corrected[i]+(1-alpha)*out[i-1]
        streams[f'ema_{alpha:g}']=out
    def integral(v):return np.r_[0,np.cumsum((v[:-1]+v[1:])*.5*np.diff(t))]*180/math.pi
    angles={k:integral(v) for k,v in streams.items()}
    for name,values in streams.items():
        crossings=np.flatnonzero((np.arange(len(t))>=onset)&(np.arange(len(t))<=end)&(direction*values>=.9*abs(target)))
        metrics[name]={'stationary_std_rad_s':float(values[quiet].std(ddof=1)),
                       'first_90_percent_delay_s':float(t[crossings[0]]-t[onset]) if len(crossings) else None,
                       'final_angle_error_deg':float(angles[name][-1]-angles['original'][-1])}
    summary={'source':'Recorded ROS2 IMU; bias and Gaussian noise added in software','seed':seed,
             'bias_rad_s':bias,'noise_std_rad_s':noise,'calibration_s':calibration,'estimated_bias_rad_s':estimate,
             'sample_interval_median_s':float(np.median(np.diff(t))),'rotation_start_s':float(t[onset]),
             'metrics':metrics,'evaluation':'Held-out stationary interval after calibration; first 90% crossing on this step-like trace'}
    return t,streams,angles,summary

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,default=Path('samples/yaw_imu.jsonl'));p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bias',type=float,default=.02);p.add_argument('--noise',type=float,default=.04);p.add_argument('--calibration',type=float,default=1)
    p.add_argument('--alphas',type=float,nargs=2,default=[.5,.1]);p.add_argument('--video',action='store_true');p.add_argument('--show',action='store_true');a=p.parse_args()
    t,s,angles,summary=analyze(a.input,a.bias,a.noise,a.calibration,a.alphas)
    a.output=new_dir(a.output)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2))
    with (a.output/'comparison.csv').open('w',newline='') as f:
        names=['time_s']+[k+'_rad_s' for k in s]+[k+'_angle_deg' for k in angles];w=csv.writer(f);w.writerow(names)
        w.writerows(zip(t,*s.values(),*angles.values()))
    import matplotlib
    matplotlib.use('TkAgg' if a.show else 'Agg')
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation,FFMpegWriter
    plt.rcParams.update({'font.size':14,'axes.spines.top':False,'axes.spines.right':False})
    for mode in ('bias','filter'):
        fig,axs=plt.subplots(2,1,figsize=(14,8),dpi=110);fig.subplots_adjust(left=.09,right=.98,bottom=.19,top=.86,hspace=.45)
        if mode=='bias':
            names=['original','injected','corrected'];colors=['#758190','#ed7b26','#177c66']
            for name,col,style in zip(names,colors,['--',':','-.']):
                axs[0].plot(t,s[name],label=name,color=col,ls=style,lw=1.8);axs[1].plot(t,angles[name],label=name,color=col,ls=style,lw=2)
            axs[0].axvspan(0,a.calibration,color='#c7e6cf',alpha=.5,hatch='//',label='zero-rate calibration')
            axs[0].set_ylabel('Gyro Z [rad/s]');axs[1].set_ylabel('Integrated yaw [deg]')
            title=f'Bias correction | added {a.bias:g} rad/s + noise std {a.noise:g} rad/s'
            info=f"Final angle error: before {summary['metrics']['injected']['final_angle_error_deg']:+.2f} deg | corrected {summary['metrics']['corrected']['final_angle_error_deg']:+.2f} deg"
        else:
            names=['corrected']+[f'ema_{v:g}' for v in a.alphas];colors=['#a5abb5','#dc852c','#2764b3']
            for name,col,style in zip(names,colors,[':', '-.', '-']):
                for ax in axs:ax.plot(t,s[name],label=name,color=col,ls=style,lw=1.6)
            for ax in axs:ax.plot(t,s['original'],color='#333',ls='--',label='original reference',lw=1.5);ax.set_ylabel('Gyro Z [rad/s]')
            onset=summary['rotation_start_s'];axs[1].set_xlim(onset-.3,onset+1.4);axs[1].set_title('Rotation onset: smoothing also delays the response',fontsize=14)
            title='EMA filter | identical corrected input, different new-sample weights'
            info=' | '.join(f"alpha {v:g}: std {summary['metrics'][f'ema_{v:g}']['stationary_std_rad_s']:.4f} rad/s, T90 {summary['metrics'][f'ema_{v:g}']['first_90_percent_delay_s']:.3f} s" for v in a.alphas)
        fig.suptitle(title,fontsize=19,color='#12568d');fig.text(.09,.06,info,fontsize=12)
        fig.text(.09,.025,f'Recorded ROS2 replay | calibration {a.calibration:g} s | bias {a.bias:g} rad/s | noise std {a.noise:g} rad/s | seed {summary["seed"]}',fontsize=11,color='#555')
        for ax in axs:ax.grid(alpha=.2);ax.legend(loc='upper left',fontsize=10,ncol=4);ax.set_xlabel('Recording time [s]')
        fig.savefig(a.output/f'{mode}.png')
        fig.canvas.draw()
        for j,axis in enumerate(axs):
            bounds=axis.get_tightbbox(fig.canvas.get_renderer()).transformed(fig.dpi_scale_trans.inverted()).expanded(1.02,1.08)
            fig.savefig(a.output/f'{mode}_panel{j}.png',bbox_inches=bounds)
        if a.video or a.show:
            cursors=[ax.axvline(0,color='#843db0',ls=':',lw=2,label='replay position') for ax in axs]
            for ax in axs:ax.legend(loc='upper left',fontsize=10,ncol=4);clock=fig.text(.78,.90,'',fontsize=14,color='#843db0')
            def update(i):
                sec=i/15
                for cursor in cursors:cursor.set_xdata([sec,sec])
                clock.set_text(f't = {sec:.2f} s');return cursors+[clock]
            ani=FuncAnimation(fig,update,frames=int(t[-1]*15)+1,interval=1000/15,blit=False)
            if a.video:ani.save(a.output/f'{mode}.mp4',writer=FFMpegWriter(fps=15,codec='libx264',extra_args=['-pix_fmt','yuv420p','-crf','19']))
            if a.show:plt.show()
        plt.close(fig)
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
