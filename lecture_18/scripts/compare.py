"""Six reproducible comparisons: authored calculations and recorded ROS alignment."""
import argparse, bisect, json, math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np


def attention(change=10):
    q = np.array([[1., 0.], [0., 1.], [1., 1.]])
    cases = []
    for masked, delta in [(False, 0), (False, change), (True, 0), (True, change)]:
        score = q @ q.T / math.sqrt(2)
        if masked: score[np.triu_indices(3, 1)] = -np.inf
        e = np.exp(score - score.max(axis=1, keepdims=True)); w = e / e.sum(axis=1, keepdims=True)
        v = np.array([[2., 0.], [0., 4.], [6.+delta, 2.]])
        cases.append(dict(masked=masked, values=v, weights=w, output=w@v))
    return dict(kind='attention', q=q, k=q, cases=cases)


def learning(rates, steps):
    from experiment import experiment
    return dict(kind='learning', cases=[experiment('learning', learning_rate=r, steps=steps) for r in rates])


def quantization(bins, value):
    x = np.linspace(-4, 4, 321); cases = []
    for b in bins:
        width = 8/b; y = -4+(np.clip(np.floor((x+4)/width), 0, b-1)+.5)*width
        probe = -4+(min(b-1, math.floor((value+4)/width))+.5)*width
        cases.append(dict(bins=b, restored=y, error_mm=np.abs(y-x)*10, probe_cm=probe,
                          probe_error_mm=abs(probe-value)*10, bound_mm=width*5))
    return dict(kind='quantization', input_cm=x, probe_input_cm=value, cases=cases)


def chunk(horizon, execute, jump):
    t=np.arange(41)*.05; goal=np.where(t<jump-1e-9,.8,-.4); cases=[]; max_step=.05
    for count in execute:
        if (40//count)*count*.05 < jump-1e-9: raise ValueError('Next observation is outside 2 s; reduce jump-time or execution count')
        x=0.; rows=[]; refresh=[]; plan=[]
        for i,now in enumerate(t):
            rows.append(x)
            if i%count==0:
                refresh.append(float(now)); planned=x; plan=[]
                for _ in range(horizon):
                    planned+=np.clip(.4*(goal[i]-planned),-max_step,max_step);plan.append(float(planned))
            # Observe at now; execute this command over the following 0.05 s.
            x=plan[i%count]
        cases.append(dict(execute=count, positions=rows, refresh_s=refresh,
                          observation_delay_s=next(v for v in refresh if v>=jump-1e-9)-jump))
    return dict(kind='chunk', horizon=horizon, dt_s=.05, max_step_m=max_step, jump_s=jump, times_s=t, target=goal, cases=cases,
                source='Authored 1D kinematic calculation; no learned policy, physics or inference latency')


def alignment(run, offset, gap):
    stamps=json.loads((run/'camera/frame_stamps.json').read_text())
    records=[json.loads(x) for x in (run/'ros/messages.jsonl').read_text().splitlines() if x.strip()]
    names=[f'panda_joint{i}' for i in range(1,8)]
    def select(kind):
        rows=[]
        for r in records:
            if r['kind']!=kind: continue
            m=r['message'];q=dict(zip(m['name'],m['position']))
            if all(n in q and math.isfinite(q[n]) for n in names): rows.append((float(r['stamp']),[q[n] for n in names]))
        return sorted(rows)
    states=select('joint_state'); actions=select('arm_command')
    if not states or not actions: raise ValueError('Recorded states and commands are required')
    ts=[r[0] for r in states];ta=[r[0] for r in actions];rows=[];skipped=0
    for p in sorted((run/'camera/frames').glob('*.jpg')):
        real=stamps[int(p.stem)];pairs=[]
        for delta in [0.,offset]:
            clock=real+delta;si=bisect.bisect_right(ts,clock)-1;ai=bisect.bisect_left(ta,clock)
            if si<0 or ai>=len(ta) or clock-ts[si]>gap or ta[ai]-clock>gap: break
            pairs.append(dict(action=actions[ai][1],state=states[si][1],action_lead_s=ta[ai]-clock,
                              state_age_s=clock-ts[si],actual_action_offset_s=ta[ai]-real))
        if len(pairs)!=2:skipped+=1;continue
        rows.append(dict(frame=p.name,t_s=real,original=pairs[0],shifted=pairs[1]))
    if not rows:raise ValueError('No paired frames: increase max-gap or reduce clock-offset')
    diff=np.array([r['shifted']['action'] for r in rows])-np.array([r['original']['action'] for r in rows])
    return dict(kind='alignment',source='Recorded ROS commands and RGB; camera clock offset injected in software',
                clock_offset_s=offset,max_gap_s=gap,rows=rows,skipped=skipped,
                joint_index=int(np.argmax(np.max(np.abs(diff),axis=0))),joint_names=names,
                max_command_difference_rad=float(np.max(np.abs(diff))))


def lora(second, steps, lr):
    target=np.diag([1.,second]);cases=[]
    for rank in [1,2]:
        a=np.random.default_rng(7).normal(0,.2,(rank,2));b=np.zeros((2,rank));history=[];loss=[]
        for _ in range(steps+1):
            delta=b@a;error=delta-target;history.append(delta.copy());loss.append(float(np.sum(error**2)))
            ga=2*b.T@error;gb=2*error@a.T;a=a-lr*ga;b=b-lr*gb
        if not np.isfinite(loss).all():raise ValueError('Unstable update: reduce learning-rate')
        cases.append(dict(rank=rank,parameters=a.size+b.size,history=np.array(history),loss=loss))
    return dict(kind='lora',base_frozen=np.eye(2),target_delta=target,cases=cases,
                rank1_optimal_squared_error=min(1.,second**2),source='Small matrix optimization; no VLA training')


def plain(v):
    if isinstance(v,np.ndarray):return v.tolist()
    if isinstance(v,dict):return {k:plain(x) for k,x in v.items()}
    if isinstance(v,list):return [plain(x) for x in v]
    return v


def draw(d,p,plt,run):
    kind=d['kind'];fig=plt.figure(figsize=(14,7.5));fig.subplots_adjust(left=.075,right=.97,bottom=.15,top=.85,wspace=.3)
    a,b=fig.subplots(1,2)
    if kind=='attention':
        c=d['cases'][min(3,int(p*4))];w=c['weights'];a.imshow(w,vmin=0,vmax=1,cmap='Blues')
        for i in range(3):
            for j in range(3):a.text(j,i,f'{w[i,j]:.3f}',ha='center',va='center',fontsize=15,color='white' if w[i,j]>.6 else 'black')
        a.set(xticks=range(3),yticks=range(3),xticklabels=['K1','K2','K3'],yticklabels=['Q1','Q2','Q3'],title='Attention weights (each row sums to 1)')
        bars=b.bar([0,1],c['output'][1],color=['#1261a0','#ec8b23']);b.bar_label(bars,fmt='%.3f',padding=4)
        b.set(xticks=[0,1],xticklabels=['Output component 1','Output component 2'],ylim=(min(0.,min(float(v['output'][1].min()) for v in d['cases']))-0.01,max(8.,max(float(v['output'][1].max()) for v in d['cases'])+1)),title='Query 2 output = weights @ V')
        title=f'Causal mask: {c["masked"]} | V3 first component: {c["values"][2,0]:g}'
        foot='Authored Q/K/V arrays. Q and K stay fixed. Changing V does not change the attention weights.'
    elif kind=='learning':
        end=max(1,int(p*(len(d['cases'][0]['history'])-1)))
        for j,c in enumerate(d['cases']):
            rows=c['history'][:end+1];x=[r['step'] for r in rows];label=f'learning rate {c["learning_rate"]:g}'
            style=dict(ls=['-','--','-.',':'][j%4],marker=['o','s','^','x'][j%4],markersize=4)
            a.plot(x,[r['w'] for r in rows],label=label,**style);b.semilogy(x,[max(r['loss'],1e-16) for r in rows],label=label,**style)
        a.axhline(3,color='black',ls=':',label='Target weight = 3');a.set(xlabel='Update step',ylabel='Weight w',title='Target weight = 3')
        zoom=a.inset_axes([.15,.12,.58,.32])
        for j,c in enumerate(d['cases']):
            if c['learning_rate']<.5:
                rs=c['history'][:end+1];zoom.plot([r['step'] for r in rs],[r['w'] for r in rs],ls=['-','--','-.',':'][j%4],marker=['o','s','^','x'][j%4],markersize=3)
        zoom.axhline(3,color='black',ls='--');zoom.set(xlim=(0,len(d['cases'][0]['history'])-1),ylim=(1.8,4),title='Zoom: rates below 0.5');zoom.tick_params(labelsize=8)
        b.set(xlabel='Update step',ylabel='Loss (log scale)',title='Loss = (2w - 6)^2 / 2')
        for ax in [a,b]:ax.legend();ax.grid(alpha=.2);ax.set_xlim(0,len(d['cases'][0]['history'])-1)
        title='Same input, target and initial weight; only the learning rate changes'
        foot='Actual gradient descent on a one-parameter model. Not a Transformer training run.'
    elif kind=='quantization':
        x=d['input_cm'];i=min(len(x)-1,int(p*(len(x)-1)));a.plot(x,x,'k--',label='Original value')
        for j,c in enumerate(d['cases']):
            style=dict(ls=['-','-.',':','--'][j%4],marker=['o','s','^','x'][j%4],markevery=32,markersize=4)
            line,=a.step(x,c['restored'],where='mid',label=f'{c["bins"]} bins',**style);b.plot(x,c['error_mm'],label=f'{c["bins"]} bins',**style);a.scatter(x[i],c['restored'][i],s=70,color=line.get_color(),marker=['o','s','^','x'][j%4])
        for ax in [a,b]:ax.axvline(x[i],color='#777',ls=':');ax.legend();ax.grid(alpha=.2);ax.set_xlabel('Original movement [cm]')
        a.set(ylabel='Restored movement [cm]',title='Midpoint reconstruction');b.set(ylabel='Absolute error [mm]',title='Representation error only')
        title='Action quantization | range -4 to +4 cm';foot='Authored numeric sweep. Dotted vertical line and large markers: selected input. No robot tracking error.'
    elif kind=='chunk':
        t=d['times_s'];i=min(len(t)-1,int(round(p*(len(t)-1))));now=t[i]
        moved=now>=d['jump_s']-1e-9
        a.axvline(.8,color='#aaa',ls='--',lw=1.5)
        a.text(.8,1.04,'First target\n+0.8 m',ha='center',transform=a.get_xaxis_transform(),fontsize=11,color='#666')
        if moved:
            a.axvline(-.4,color='#222',lw=2)
            a.text(-.4,1.04,'New target\n-0.4 m',ha='center',transform=a.get_xaxis_transform(),fontsize=11)
        else:a.axvline(.8,color='#222',lw=2)
        colors=plt.rcParams['axes.prop_cycle'].by_key()['color'];n=len(d['cases'])
        for j,c in enumerate(d['cases']):
            y=n-1-j;color=colors[j%len(colors)];x=c['positions'][i]
            observed=moved and now>=d['jump_s']+c['observation_delay_s']-1e-9
            a.plot([-.55,.95],[y,y],color='#ddd',lw=1,zorder=0)
            a.scatter(x,y,s=200,color=color,zorder=3)
            direction=np.sign(c['positions'][min(i+1,len(t)-1)]-x)
            if direction:a.annotate('',xy=(x+.12*direction,y),xytext=(x,y),arrowprops=dict(arrowstyle='->',color=color,lw=2))
            status='new target observed' if observed else ('old plan continues' if moved else 'toward first target')
            a.text(-.55,y+.20,f'Execute {c["execute"]}: {status}',color=color,fontsize=12)
            a.text(x,y-.17,f'{x:.2f} m',ha='center',fontsize=11,color=color)
            b.plot(t[:i+1],c['positions'][:i+1],color=color,lw=2.5,ls=['-','-.',':','--'][j%4],marker=['o','s','^','x'][j%4],markevery=4,markersize=4,label=f'Execute {c["execute"]}')
            next_obs=d['jump_s']+c['observation_delay_s']
            b.axvline(next_obs,color=color,ls=':',alpha=.7)
        a.set(xlim=(-.6,1),ylim=(-.5,n-.5),yticks=[],xlabel='Position [m]')
        b.step(t,d['target'],'k--',where='post',label='Target');b.axvline(now,color='#777',lw=1)
        b.axvspan(d['jump_s'],max(d['jump_s']+c['observation_delay_s'] for c in d['cases']),color='#ffe6b3',alpha=.4)
        b.set(xlabel='Time [s]',ylabel='Position [m]',ylim=(-.6,1),xlim=(0,2),title='Target changes while both points are moving');b.legend(loc='upper right',fontsize=10)
        title=f't = {now:.2f} s | '+('Target changed before arrival' if moved else 'Both points move toward the first target')
        foot=f'H={d["horizon"]}; dt=0.05 s; max step=0.05 m. Dotted lines: re-observation; gray line: now; shaded band: observation delay. 1D calculation.'
    elif kind=='alignment':
        rows=d['rows'];i=min(len(rows)-1,int(p*(len(rows)-1)));r=rows[i];j=d['joint_index'];t0=rows[0]['t_s']
        a.imshow(plt.imread(run/'camera/frames'/r['frame']));a.axis('off');a.set_title(f'Actual RGB | {r["t_s"]-t0:.2f} s from first pair')
        times=[v['t_s']-t0 for v in rows]
        for key,label,style in [('original','Original camera clock','-'),('shifted',f'Camera clock +{d["clock_offset_s"]:.2f} s','--')]:b.plot(times,[v[key]['action'][j] for v in rows],label=label,ls=style)
        b.axvline(r['t_s']-t0,color='black',ls=':',label='Selected RGB time');b.set(xlabel='Actual RGB time from first pair [s]',ylabel=f'{d["joint_names"][j]} command [rad]',title='Commands associated with the SAME RGB');b.legend();center=r['t_s']-t0;b.set_xlim(max(times[0],center-2),min(times[-1],center+2))
        b.text(.03,.06,f"Current pair: {r['original']['action'][j]:.3f} / {r['shifted']['action'][j]:.3f} rad",transform=b.transAxes,fontsize=11)
        title='Time alignment | identical images, different camera clock'
        foot=f'Recorded joint commands (no gripper). Software clock shift. {len(rows)} paired images; gap limit {d["max_gap_s"]:g} s.'
    else:
        plt.close(fig);fig=plt.figure(figsize=(14,7.5));grid=fig.add_gridspec(2,3,height_ratios=[1,1.1]);fig.subplots_adjust(left=.07,right=.97,bottom=.15,top=.85,hspace=.6)
        end=max(1,int(p*(len(d['cases'][0]['loss'])-1)));mats=[d['target_delta']]+[c['history'][end] for c in d['cases']]
        for j,(mat,label) in enumerate(zip(mats,['Target delta','Rank 1: B @ A','Rank 2: B @ A'])):
            ax=fig.add_subplot(grid[0,j]);ax.imshow(mat,vmin=-.1,vmax=1,cmap='Blues');ax.set(xticks=[],yticks=[],title=label)
            for row in range(2):
                for col in range(2):ax.text(col,row,f'{mat[row,col]:.3f}',ha='center',va='center',color='white' if mat[row,col]>.6 else 'black',fontsize=14)
        ax=fig.add_subplot(grid[1,:])
        for j,c in enumerate(d['cases']):ax.semilogy(range(end+1),np.maximum(c['loss'][:end+1],1e-16),ls=['-','-.'][j],marker=['o','s'][j],markevery=max(1,end//12),markersize=4,label=f'Rank {c["rank"]}')
        ax.axhline(max(d['rank1_optimal_squared_error'],1e-16),color='gray',ls='--',label='Best rank-1 squared error');ax.set(xlabel='Update step',ylabel='Sum of squared errors',xlim=(0,len(d['cases'][0]['loss'])-1));ax.legend();ax.grid(alpha=.2)
        title='Frozen base W; optimize only A and B'
        foot='Actual 2 x 2 optimization. Rank 1: 4 trainable values; rank 2: 8. This small example does not save parameters.'
    fig.suptitle(title,fontsize=18);fig.text(.07,.035,foot,fontsize=10,color='#555');return fig


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=['attention','learning','quantization','chunk','alignment','lora'])
    p.add_argument('--output',type=Path,required=True);p.add_argument('--video',action='store_true');p.add_argument('--show',action='store_true')
    p.add_argument('--future-change',type=float,default=10);p.add_argument('--rates',type=float,nargs='+',default=[.1,.45,.6]);p.add_argument('--steps',type=int)
    p.add_argument('--bins',type=int,nargs='+',default=[4,32]);p.add_argument('--value',type=float,default=.8)
    p.add_argument('--horizon',type=int,default=8);p.add_argument('--execute',type=int,nargs='+',default=[2,8]);p.add_argument('--jump-time',type=float,default=.55)
    p.add_argument('--run',type=Path,default=Path('samples/pick_run'));p.add_argument('--clock-offset',type=float,default=.2);p.add_argument('--max-gap',type=float,default=.12)
    p.add_argument('--second',type=float,default=.5);p.add_argument('--learning-rate',type=float,default=.15);a=p.parse_args()
    if not all(math.isfinite(x) for x in [a.future_change,*a.rates,a.value,a.jump_time,a.clock_offset,a.max_gap,a.second,a.learning_rate]):p.error('All numbers must be finite')
    if not (0<=a.second<=1 and 0<a.learning_rate<=.2 and 0<=a.clock_offset<=1 and a.max_gap>0 and 0<a.jump_time<2 and -4<=a.value<=4):p.error('Check ranges: second 0..1, learning-rate (0,.2], clock-offset 0..1, jump-time (0,2), value -4..4')
    if not (1<=a.horizon<=40 and all(1<=x<=min(a.horizon,20) for x in a.execute) and all(2<=x<=256 for x in a.bins) and all(x>0 for x in a.rates)):p.error('Invalid horizon, execution count (max 20), bins or rates')
    steps=a.steps if a.steps is not None else (300 if a.kind=='lora' else 12)
    if not 1<=steps<=1000 or (a.kind=='learning' and steps>100):p.error('Steps: 1..100 for learning, 1..1000 otherwise')
    f={'attention':lambda:attention(a.future_change),'learning':lambda:learning(a.rates,steps),'quantization':lambda:quantization(a.bins,a.value),'chunk':lambda:chunk(a.horizon,a.execute,a.jump_time),'alignment':lambda:alignment(a.run,a.clock_offset,a.max_gap),'lora':lambda:lora(a.second,steps,a.learning_rate)}
    d=f[a.kind]();a.output=new_dir(a.output);(a.output/'result.json').write_text(json.dumps(plain(d),ensure_ascii=False,indent=2,allow_nan=False))
    import matplotlib
    matplotlib.use('TkAgg' if a.show else 'Agg')
    import matplotlib.pyplot as plt
    snapshot=1.
    if a.kind=='chunk':snapshot=min(1.,(a.jump_time+max(c['observation_delay_s'] for c in d['cases'])/2)/2)
    if a.kind=='alignment':
        errors=[max(abs(x-y) for x,y in zip(r['original']['action'],r['shifted']['action'])) for r in d['rows']]
        snapshot=int(np.argmax(errors))/max(1,len(errors)-1)
    fig=draw(d,snapshot,plt,a.run);fig.savefig(a.output/'comparison.png',dpi=120)
    if a.video:
        import subprocess
        plt.close(fig);frames=a.output/'frames';frames.mkdir()
        frame_count=96 if a.kind=='chunk' else 64
        for i in range(frame_count):
            f=draw(d,i/(frame_count-1),plt,a.run);f.savefig(frames/f'{i:04}.png',dpi=90);plt.close(f)
        subprocess.run(['ffmpeg','-v','error','-framerate','8','-i',str(frames/'%04d.png'),'-c:v','libx264','-pix_fmt','yuv420p','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-movflags','+faststart',str(a.output/'comparison.mp4')],check=True)
        for f in frames.iterdir():f.unlink()
        frames.rmdir();fig=draw(d,snapshot,plt,a.run)
    print(f'{a.kind}: result.json and comparison.png saved to {a.output}')
    if a.show:plt.show()
    plt.close('all')


if __name__=='__main__':main()
