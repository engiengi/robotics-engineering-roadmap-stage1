"""Editable Attention, optimization, quantization, control and recorded-data labs."""
import bisect
from functools import lru_cache
import argparse
import json
from pathlib import Path
import numpy as np
from compare import chunk, alignment, lora
ROOT=Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def recording():
    run=ROOT/'samples/pick_run'
    stamps=json.loads((run/'camera/frame_stamps.json').read_text());records=[json.loads(x) for x in (run/'ros/messages.jsonl').read_text().splitlines() if x.strip()]
    names=[f'panda_joint{i}' for i in range(1,8)]
    def select(kind):
        result=[]
        for r in records:
            if r['kind']!=kind:continue
            m=r['message'];q=dict(zip(m['name'],m['position']))
            if all(n in q and np.isfinite(q[n]) for n in names):result.append((float(r['stamp']),[q[n] for n in names]))
        return sorted(result)
    return [(p.name,stamps[int(p.stem)]) for p in sorted((run/'camera/frames').glob('*.jpg'))],select('joint_state'),select('arm_command')

@lru_cache(maxsize=64)
def aligned_frames(offset,gap):
    frames,states,actions=recording();ts=[r[0] for r in states];ta=[r[0] for r in actions]
    def pair(clock):
        si=bisect.bisect_right(ts,clock)-1;ai=bisect.bisect_left(ta,clock)
        if si<0 or ai>=len(ta) or clock-ts[si]>gap or ta[ai]-clock>gap:return None
        return dict(state=states[si][1],action=actions[ai][1],state_age_s=clock-ts[si],action_lead_s=ta[ai]-clock)
    rows=[dict(frame=name,t_s=t,original=pair(t),shifted=pair(t+offset)) for name,t in frames]
    return dict(rows=rows,skipped=sum(r['shifted'] is None for r in rows),source='One recorded episode; injected camera clock offset')

def matrix(text):
    value=np.asarray(json.loads(text),float)
    if value.shape!=(3,2) or not np.isfinite(value).all() or abs(value).max()>100:raise ValueError('Q/K/V: 유한한 -100~100 값의 3×2 JSON 배열을 입력하세요.')
    return value


def render(kind,axs,p):
    a,b=axs if axs is not None else (None,None)
    if kind=='attention':
        q,k,v=[matrix(p[key]) for key in ['q','k','v']];scores=q@k.T/np.sqrt(2);mask=np.triu(np.ones((3,3),bool),1) if p['mask'] else np.zeros((3,3),bool)
        s=np.where(mask,-np.inf,scores);e=np.exp(s-s.max(axis=1,keepdims=True));w=e/e.sum(axis=1,keepdims=True);out=w@v
        data=dict(scores=scores,masked=mask,weights=w,output=out)
        if a is not None:
            a.imshow(w,vmin=0,vmax=1,cmap='Blues');a.set(title='Attention weights',xlabel='Key',ylabel='Query',xticks=range(3),yticks=range(3))
            for i in range(3):
                for j in range(3):a.text(j,i,f'{w[i,j]:.2f}',ha='center',color='white' if w[i,j]>.6 else 'black')
            b.bar(np.arange(3)-.18,out[:,0],.36,label='Output 1');b.bar(np.arange(3)+.18,out[:,1],.36,label='Output 2',hatch='//');b.set(xticks=range(3),title='Output = weights @ V',xlabel='Query',ylabel='Output [unitless]');b.legend()
    elif kind=='learning':
        w=p['initial'];history=[]
        for step in range(p['steps']+1):
            loss=(2*w-6)**2/2;history.append([step,w,loss]);w-=p['rate']*2*(2*w-6)
        data=dict(history=np.array(history));h=data['history']
        if a is not None:
            a.plot(h[:,0],h[:,1],'.-',label='Learned w');a.axhline(3,color='g',ls='--',label='Target w = 3');a.legend();a.set(xlabel='Update step',ylabel='w',title='Target: w = 3')
            b.semilogy(h[:,0],np.maximum(h[:,2],1e-16));b.set(xlabel='Update step',ylabel='Loss (log)',title='Loss = (2w - 6)^2 / 2');b.grid()
    elif kind=='quantization':
        x=np.linspace(-4,4,801);width=8/p['bins'];tokens=np.clip(np.floor((x+4)/width),0,p['bins']-1).astype(int);y=-4+(tokens+.5)*width;token=int(np.clip(np.floor((p['value']+4)/width),0,p['bins']-1));restored=-4+(token+.5)*width
        data=dict(token=token,restored_cm=restored,error_mm=10*abs(restored-p['value']),width_cm=width)
        if a is not None:
            a.plot(x,x,'--',label='Original');a.step(x,y,label='Restored');a.scatter(p['value'],restored,color='r',s=70,label='Selected input');a.set(title=f'Token {token} -> {restored:.3f} cm',xlabel='Input [cm]',ylabel='Restored [cm]');a.legend()
            b.plot(x,abs(y-x)*10,label='Quantization error');b.scatter(p['value'],data['error_mm'],color='r',s=70,label='Selected input');b.legend();b.set(xlabel='Input [cm]',ylabel='Error [mm]',title=f"Probe error {data['error_mm']:.3f} mm")
    elif kind=='chunk':
        if p['execute']>p['horizon']:raise ValueError('실행 개수는 생성 길이보다 클 수 없습니다.')
        data=chunk(p['horizon'],[p['execute']],p['jump']);c=data['cases'][0];index=min(40,int(p['progress']*40));t=data['times_s'];x=c['positions'][index];goal=data['target'][index]
        if a is not None:
            a.axvline(goal,color='g',label='Current target');a.scatter(x,0,s=200,label='Current position');a.annotate(f'Position {x:.2f}',(x,0),xytext=(x,.3),ha='center');a.set(xlim=(-.6,1),ylim=(-1,1),yticks=[],xlabel='Position [m]',title=f'Time {t[index]:.2f} s');a.legend()
            b.plot(t,c['positions'],label='Position');b.step(t,data['target'],where='post',ls='--',label='Target');b.axvline(t[index],color='orange',ls=':',label='Selected time');
            for i,refresh in enumerate(c['refresh_s']):b.axvline(refresh,color='gray',ls='-.',alpha=.5,label='Observe / replan' if i==0 else None)
            b.set(xlabel='Time [s]',ylabel='Position [m]',title=f"Observation delay {c['observation_delay_s']:.2f} s");b.legend()
    elif kind=='alignment':
        data=aligned_frames(p['offset'],p['gap']);rows=data['rows'];index=min(len(rows)-1,int(p['progress']*(len(rows)-1)));row=rows[index];joint=p['joint']-1
        if a is not None:
            from matplotlib.image import imread
            a.imshow(imread(ROOT/'samples/pick_run/camera/frames'/row['frame']));a.axis('off');a.set_title(f"RGB {row['frame']} | excluded {data['skipped']} / {len(rows)}")
            t=np.array([r['t_s'] for r in rows]);t-=t[0]
            for key,label,style in [('original','Original clock','--'),('shifted','Shifted clock','-')]:b.plot(t,[r[key]['action'][joint] if r[key] else np.nan for r in rows],ls=style,label=label)
            b.plot(t,[r['shifted']['state'][joint] if r['shifted'] else np.nan for r in rows],ls=':',label='Shifted state');b.axvline(t[index],color='orange',ls=':',label='Selected time');b.set(xlabel='Actual RGB time from first frame [s]',ylabel=f'Joint {joint+1} [rad]',title='Selected frame: '+('paired' if row['shifted'] else 'EXCLUDED (gap / episode boundary)'));b.legend(fontsize=8)

    else:
        data=lora(p['second'],p['steps'],p['rate']);c=data['cases'][p['rank']-1]
        if a is not None:
            a.imshow(c['history'][-1],vmin=-.1,vmax=1,cmap='Blues');a.set(title='Learned B @ A',xlabel='Column',ylabel='Row',xticks=[0,1],yticks=[0,1])
            for i in range(2):
                for j in range(2):a.text(j,i,f"{c['history'][-1,i,j]:.3f}",ha='center',color='white' if c['history'][-1,i,j]>.5 else 'black')
            b.semilogy(np.maximum(c['loss'],1e-16));b.set(xlabel='Step',ylabel='Squared error',title=f"Rank {p['rank']} | trainable values {c['parameters']}")
    return data

FIELDS={
'attention':{'q':('Q: 3×2 JSON','[[1,0],[0,1],[1,1]]'),'k':('K: 3×2 JSON','[[1,0],[0,1],[1,1]]'),'v':('V: 3×2 JSON','[[2,0],[0,4],[6,2]]'),'mask':('Causal mask: 0 꺼짐 / 1 켜짐',0,0,1)},
'learning':{'rate':('학습률',.1,.001,.8),'initial':('처음 가중치 w',2.,-5,8),'steps':('업데이트 횟수',30,1,100)},
'quantization':{'bins':('구간 수',8,2,128),'value':('행동값 [cm]',.8,-4,4)},
'chunk':{'horizon':('한 번에 생성할 행동 개수',8,1,16),'execute':('다시 관찰 전 실행 개수',8,1,16),'jump':('목표가 바뀌는 시각 [s]',.55,.1,1.2),'progress':('재생 위치',0.,0,1)},
'alignment':{'offset':('카메라 시계에 더할 시간 [s]',0.,-.5,.5),'gap':('최대 짝짓기 간격 [s]',.12,.01,.5),'joint':('관찰할 관절',4,1,7),'progress':('프레임 위치',0.,0,1)},
'lora':{'rank':('행렬 Rank',1,1,2),'second':('목표 행렬의 두 번째 대각값',.5,0.,1.),'rate':('학습률',.15,.01,.2),'steps':('업데이트 횟수',100,1,300)}}

def main():
    p=argparse.ArgumentParser();p.add_argument('kind',choices=FIELDS);args=p.parse_args()
    from lab_ui import Lab
    note='Q/K/V·학습·양자화·Chunk는 개념을 위한 작은 계산 모델입니다. Alignment는 제공된 실제 RGB·관절 기록을 사용하며, 시계 오차만 소프트웨어로 추가합니다.'
    Lab('18강 | '+args.kind,FIELDS[args.kind],lambda ax,p:render(args.kind,ax,p),ROOT,note).run()
if __name__=='__main__':main()
