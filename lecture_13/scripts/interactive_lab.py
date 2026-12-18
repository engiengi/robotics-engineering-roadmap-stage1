"""Interactive exploration of recorded LiDAR and IMU samples."""
import argparse,json,sys
from pathlib import Path
import numpy as np
from matplotlib.patches import Patch
from sampling_experiment import scan_points,target_hits
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'part2/scripts'))
from filter_experiment import analyze


def render(kind,axs,p):
    a,b=axs if axs is not None else (None,None)
    if kind=='sampling':
        data=json.loads((ROOT/'samples/sampling'/('far.json' if p['far'] else 'near.json')).read_text());scan=data['scans'][0];r,theta,valid=scan_points(scan);hits=target_hits(scan,data['case'])
        if p['phase']>=p['step']:raise ValueError('시작 인덱스는 선택 간격보다 작아야 합니다.')
        chosen=valid&(np.arange(len(r))%p['step']==p['phase']);counts=[int(hits[k::p['step']].sum()) for k in range(p['step'])]
        result=dict(case=data['case'],selected_hits=int((hits&chosen).sum()),phase_counts=counts,source='Recorded scan; software subsampling, unchanged physical resolution')
        if a is not None:
            deg=np.rad2deg(theta);a.scatter(deg[valid],r[valid],s=8,c='gray',label='Recorded');a.scatter(deg[chosen],r[chosen],s=40,c='orange',marker='x',label='Selected');a.set(xlim=(-2,3),ylim=(0,6.5),xlabel='Angle [deg]',ylabel='Range [m]',title=f"{data['case']['distance_m']} m | selected hits {result['selected_hits']}");a.legend()
            bars=b.bar(range(p['step']),counts,color=['orange' if k==p['phase'] else 'gray' for k in range(p['step'])])
            bars[p['phase']].set_hatch('//');bars[p['phase']].set_edgecolor('black')
            b.legend(handles=[Patch(color='gray',label='Other starting indices'),Patch(facecolor='orange',edgecolor='black',hatch='//',label='Selected index')],fontsize=8)
            b.set(xlabel='Starting index',ylabel='Obstacle returns [count]',title=f"Same recorded scan | selected index {p['phase']} = {result['selected_hits']} returns")
    else:
        t,streams,angles,result=analyze(ROOT/'part2/samples/yaw_imu.jsonl',p['bias'],p['noise'],p['calibration'],[p['alpha']]);result.update(time_s=t,streams=streams,angles_deg=angles)
        if a is not None:
            for name,style in zip(['original','injected','corrected',f"ema_{p['alpha']:g}"],['--',':','-.','-']):
                a.plot(t,streams[name],label=name,ls=style,alpha=.8);b.plot(t,angles[name],label=name,ls=style)
            a.axvspan(0,p['calibration'],color='g',alpha=.1,hatch='//',label='Calibration interval');a.set(xlabel='Time [s]',ylabel='Gyro Z [rad/s]',title='Calibration interval shaded');a.legend(fontsize=8)
            b.set(xlabel='Time [s]',ylabel='Integrated yaw [deg]',title='Bias drift and filter delay');b.legend(fontsize=8)
    return result

FIELDS={'sampling':{'far':('기록 거리: 0 가까이 / 1 멀리',0,0,1),'step':('몇 개마다 선택할까요?',10,1,40),'phase':('처음 선택할 인덱스',0,0,39)},'filter':{'bias':('추가할 바이어스 [rad/s]',.02,-.1,.1),'noise':('추가할 노이즈 표준편차 [rad/s]',.04,0.,.15),'calibration':('처음 영점 보정 구간 [s]',1.,.2,1.4),'alpha':('새 샘플의 가중치 (EMA)',.1,.01,1.)}}

def main():
    p=argparse.ArgumentParser();p.add_argument('kind',choices=FIELDS);args=p.parse_args()
    from lab_ui import Lab
    Lab('13강 | '+args.kind,FIELDS[args.kind],lambda ax,p:render(args.kind,ax,p),ROOT,'저장된 실제 센서 기록을 사용합니다. LiDAR는 기록의 선택 간격을 바꾸고, IMU는 같은 기록에 오차를 추가하여 보정·필터 효과를 비교합니다.').run()
if __name__=='__main__':main()
