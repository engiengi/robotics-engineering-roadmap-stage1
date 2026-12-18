"""Inspect actual LaserScan recordings at different distances and sampling phases."""
import argparse,json,math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np

def scan_points(record):
    r=np.asarray(record['ranges'],float);theta=record['angle_min']+np.arange(len(r))*record['angle_increment']
    valid=np.isfinite(r)&(r>=record['range_min'])&(r<=record['range_max'])
    return r,theta,valid

def target_hits(record,case):
    r,theta,valid=scan_points(record)
    return valid&(abs(r*np.cos(theta)-case['distance_m'])<.04)&(abs(r*np.sin(theta)-case['center_y_m'])<=case['width_m']/2+.003)

def summarize(data,step):
    scans=data['scans'];all_counts=[[int(target_hits(m,data['case'])[k::step].sum()) for k in range(step)] for m in scans]
    return {'case':data['case'],'scan_count':len(scans),'original_spacing_deg':math.degrees(scans[0]['angle_increment']),
            'selected_spacing_deg':step*math.degrees(scans[0]['angle_increment']),'step':step,
            'source_hit_counts':[int(target_hits(m,data['case']).sum()) for m in scans],
            'phase_hit_counts_per_scan':all_counts,'first_scan_phases_with_hits':sum(n>0 for n in all_counts[0]),
            'meaning':'Subsampling recorded directions; not a different sensor or a measured detection probability'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inputs',type=Path,nargs='+',default=[Path('samples/sampling/near.json'),Path('samples/sampling/far.json')]);p.add_argument('--step',type=int,default=10)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--video',action='store_true');p.add_argument('--show',action='store_true');a=p.parse_args()
    if not 1<=a.step<=100:raise SystemExit('step must be 1–100')
    data=[json.loads(latest_path(p).read_text()) for p in a.inputs];summaries=[summarize(d,a.step) for d in data];a.output=new_dir(a.output)
    (a.output/'summary.json').write_text(json.dumps(summaries,indent=2))
    import matplotlib
    matplotlib.use('TkAgg' if a.show else 'Agg')
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation,FFMpegWriter
    plt.rcParams.update({'font.size':14,'axes.spines.top':False,'axes.spines.right':False})
    # Per-distance comparison, using source samples rather than reconstructed rays.
    fig,axs=plt.subplots(1,len(data),figsize=(14,6),squeeze=False,dpi=110);fig.subplots_adjust(left=.07,right=.98,bottom=.24,top=.78,wspace=.22)
    for ax,d in zip(axs[0],data):
        m=d['scans'][0];r,th,v=scan_points(m);ang=np.degrees(th);sel=v&(np.arange(len(r))%a.step==0);hits=target_hits(m,d['case'])
        ax.scatter(ang[v],r[v],s=18,color='#a1a7ad',label=f"original {math.degrees(m['angle_increment']):.3g} deg");ax.scatter(ang[sel],r[sel],s=60,color='#e78022',label=f'every {a.step}th sample',marker='x')
        half=math.degrees(math.atan(d['case']['width_m']/2/d['case']['distance_m']));b=d['case']['bearing_deg']
        ax.axvspan(b-half,b+half,color='#6bc7bd',alpha=.15);ax.set_xlim(-2,3);ax.set_ylim(0,6.5);ax.set_xlabel('Measured angle [deg]');ax.set_ylabel('Range [m]');ax.grid(alpha=.2)
        ax.set_title(f"Target at {d['case']['distance_m']:g} m | width {100*d['case']['width_m']:g} cm | hits {hits.sum()} -> {hits[::a.step].sum()}");ax.legend(fontsize=11)
    fig.suptitle('Obstacle sampling | actual ROS2 LaserScan, phase 0',fontsize=20,color='#12568d')
    fig.text(.07,.06,'Grey: original recorded returns. Orange: selected directions. Green band: target angular extent.\nInvalid ranges are excluded. Missing orange obstacle returns do not mean the path is clear.',fontsize=12)
    fig.savefig(a.output/'distance.png');plt.close(fig)
    for mode in ('distance','phase'):
        fig,(ax,bar)=plt.subplots(1,2,figsize=(14,7),gridspec_kw={'width_ratios':[1.65,1]},dpi=110)
        fig.subplots_adjust(left=.07,right=.98,bottom=.23,top=.83,wspace=.23)
        def frame(i):
            idx=min(i//60,len(data)-1) if mode=='distance' else len(data)-1
            d=data[idx];m=d['scans'][0];phase=0 if mode=='distance' else (i//15)%a.step
            r,th,v=scan_points(m);deg=np.degrees(th);chosen=v&(np.arange(len(r))%a.step==phase);hits=target_hits(m,d['case'])
            ax.clear();bar.clear();ax.scatter(deg[v],r[v],s=22,c='#a1a7ad',label='Original recorded scan');ax.scatter(deg[chosen],r[chosen],s=65,c='#e78022',marker='x',label='Selected samples')
            ax.set(xlim=(-2,3),ylim=(0,6.5),xlabel='Angle [deg]',ylabel='Range [m]');ax.grid(alpha=.2);ax.legend(fontsize=11)
            counts=summaries[idx]['phase_hit_counts_per_scan'][0];bar.bar(range(a.step),counts,color=['#e78022' if k==phase else '#a1a7ad' for k in range(a.step)])
            bar.set(xlabel='Starting index within a group',ylabel='Points on the obstacle',xticks=range(a.step),ylim=(0,max(counts)+1));bar.grid(axis='y',alpha=.2)
            fig.suptitle(f"Distance {d['case']['distance_m']:g} m | width {100*d['case']['width_m']:g} cm | spacing {a.step*math.degrees(m['angle_increment']):.3g} deg | phase {phase}",fontsize=20,color='#12568d')
            ax.set_title(f'Obstacle points: {hits.sum()} original -> {int(hits[phase::a.step].sum())} selected')
            bar.set_title(f'{sum(c>0 for c in counts)} / {a.step} phases retain a point')
        fig.text(.07,.045,'Recorded ROS2 data replay. Sampling phase is changed in software; the physical scene is fixed.\nCounts describe this saved scan and ROI, not a sensor detection probability.',fontsize=12,color='#555')
        frame(0);fig.savefig(a.output/f'{mode}_replay.png')
        if a.video or a.show:
            frames=max(len(data)*60,120) if mode=='distance' else a.step*15
            ani=FuncAnimation(fig,frame,frames=frames,interval=1000/15,blit=False)
            if a.video:ani.save(a.output/f'{mode}.mp4',writer=FFMpegWriter(fps=15,codec='libx264',extra_args=['-pix_fmt','yuv420p','-crf','19']))
            if a.show:plt.show()
        plt.close(fig)
    print(json.dumps(summaries,indent=2))
if __name__=='__main__':main()
