"""Motor experiments. Educational electrical/mechanical models, SI units."""
import argparse
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
TAU=2*np.pi


def joint_load(p):
    # Go2-like knee example; a selected actuator's nominal envelope is NOT a measured curve.
    length=.213;mass=p['mass'];g=9.81;theta=np.deg2rad(p['pose']);x=length*np.sin(theta);z=-length*np.cos(theta)
    force=np.array([p['fx'],p['support']*mass*g]);torque=x*force[1]-z*force[0]
    inertia=.0011+.154*(.00548**2+.115**2)+.0000096+.04*length**2
    swing_acc=4*(np.pi/3)/p['swing']**2;swing_speed=2*(np.pi/3)/p['swing']
    # Separate support/swing/landing load cases. Landing deceleration is 15 m/s².
    gravity=.154*g*(.00548*np.cos(theta)+.115*np.sin(theta))+.04*g*length*np.sin(theta)
    landing_force=p['support']*mass*(g+15);landing_x=-.15;landing_z=-np.sqrt(length**2-landing_x**2)
    landing_moment=abs(landing_x*landing_force-landing_z*(-.1*landing_force))
    acc=np.array([25,swing_acc,100]);speeds=np.array([3,swing_speed,-4])
    loads=np.array([abs(torque)+abs(gravity),inertia*swing_acc+abs(gravity),landing_moment+abs(gravity)+inertia*100])
    return dict(joint_torque=torque,x=x,z=z,force=force,loads=loads,
                joint_accelerations=acc,joint_speeds=speeds,landing_force_N=landing_force,
                source='Go2-like 0.213 m link; separate support/swing/landing load cases, 15 m/s² landing deceleration; not a contact simulation')


def motor_design(p):
    result=joint_load(p)
    loads=result['loads'];acc=result['joint_accelerations'];speeds=result['joint_speeds']
    ratio=p['ratio'];eta=.95;module_inertia=.0001002*9**2
    required=loads/(ratio*eta)+module_inertia*ratio*acc
    duty=np.array([p['stance'],1-p['stance']-.05,.05])
    rms=float(np.sqrt(np.sum(duty*required**2)));rpm=abs(speeds*ratio)*60/TAU
    return dict(result,module_torques=required,
                module_rpm=rpm,rms=rms,reflected_inertia=module_inertia*ratio**2,
                rated_torque_margin=18-1.2*rms,peak_torque_margin=53-1.2*max(abs(required)),speed_margin_rpm=235-max(rpm))


def render(kind,axs,p):
    a,b=(axs if axs is not None else (None,None))
    if kind=='commutation':
        # Two phases energized at each step; reverse reverses the sequence.
        if p['direction'] not in (-1,1):raise ValueError('통전 순서는 1 또는 -1입니다.')
        sequence=np.array([[1,-1,0],[1,0,-1],[0,1,-1],[-1,1,0],[-1,0,1],[0,-1,1]])
        step=int(np.floor(p['progress']));index=(p['direction']*step)%6
        current=sequence[index];angles=np.array([0,2*np.pi/3,4*np.pi/3])
        field=np.array([current@np.cos(angles),current@np.sin(angles)])
        electrical=(-np.pi/6+p['direction']*step*np.pi/3);mechanical=electrical/p['poles']
        result=dict(currents=current,field=field,electrical_deg=np.rad2deg(electrical),mechanical_deg=np.rad2deg(mechanical),source='Quasi-static alignment of a two-phase field; no acceleration model')
        if a is not None:
            colors=['#c62828','#218739','#2457c5']
            for i,(phase,angle) in enumerate(zip('UVW',angles)):
                vec=current[i]*np.array([np.cos(angle),np.sin(angle)])
                axis=np.array([np.cos(angle),np.sin(angle)])
                a.plot([-1.35*axis[0],1.35*axis[0]],[-1.35*axis[1],1.35*axis[1]],ls=':',color=colors[i],alpha=.3)
                a.arrow(0,0,*vec,width=.02,length_includes_head=True,color=colors[i])
                a.plot([],[],color=colors[i],label=f'{phase}상 전류 {current[i]:+d} A의 자기장')
                a.text(1.45*np.cos(angle),1.45*np.sin(angle),f'{phase} +축',ha='center',color=colors[i])
            a.arrow(0,0,*field,width=.04,color='#e88900',length_includes_head=True)
            a.plot([],[],color='#e88900',lw=3,label='합성 자기장 = 세 상의 합')
            a.set(xlim=(-2,2),ylim=(-2,2),title=f'통전 {step}단계 · '+('정방향' if p['direction']==1 else '역방향'))
            a.set_aspect('equal');a.legend(loc='upper left',bbox_to_anchor=(1.03,1),fontsize=9,frameon=False)
            a.set_xticks([]);a.set_yticks([])
            a.set_xlabel('+ 전류: 해당 상의 +축 방향 / − 전류: 반대 방향\n0 A인 상은 화살표가 없습니다.',fontsize=10)
            rotor=np.array([np.cos(mechanical),np.sin(mechanical)])
            origin=-np.pi/6/p['poles'];start=np.array([np.cos(origin),np.sin(origin)])
            b.plot([0,start[0]],[0,start[1]],'--',color='gray',label='0단계의 시작 방향')
            b.arrow(0,0,*rotor,width=.035,color='#2457c5',length_includes_head=True)
            b.plot([],[],color='#2457c5',lw=3,label='회전자에 표시한 기준 방향')
            arc=np.linspace(origin,mechanical,max(2,min(1000,step*20+2)))
            b.plot(.65*np.cos(arc),.65*np.sin(arc),color='#2457c5',alpha=.5)
            delta=p['direction']*step*60
            b.set(xlim=(-1.5,1.5),ylim=(-1.5,1.5),title=f'회전자 · 시작에서 {delta/p["poles"]:+.1f}° 이동')
            b.set_aspect('equal');b.set_xticks([]);b.set_yticks([])
            b.legend(loc='upper left',bbox_to_anchor=(1.03,1),fontsize=9,frameon=False)
            b.text(1.03,.55,f'시작부터 누적 이동\n자기장: {step} × {p["direction"]*60:+d}° = {delta:+d}°\n회전자: {delta:+d}° ÷ {p["poles"]}\n          = {delta/p["poles"]:+.1f}°\n\n극쌍 {p["poles"]}개: 자기장 {p["poles"]}바퀴에\n회전자 1바퀴',transform=b.transAxes,fontsize=10,va='top')
            b.set_xlabel('자기장에 정렬되는 회전자 위치를 단계별로 표시합니다.',fontsize=10)
    elif kind=='pwm':
        t=np.arange(0,.04,2e-6);voltage=np.where((t*1000)%1<p['duty'],24.,0.);emf=.08*p['speed'];i=np.empty_like(t);i[0]=0
        decay=np.exp(-2e-6/p['inductance']*p['resistance'])
        for k in range(1,len(t)):i[k]=i[k-1]*decay+(voltage[k-1]-emf)/p['resistance']*(1-decay)
        result=dict(time_s=t,voltage=voltage,current=i,back_emf=emf,source='Ideal bipolar-current RL path, prescribed speed, 1 kHz PWM; no mechanical acceleration')
        if a is not None:
            a.plot(t*1000,i,label='권선 전류');a.set(xlabel='시간 [ms]',ylabel='전류 [A]',title='전류 상승과 PWM 리플');a.grid();a.legend(fontsize=9)
            take=t>=.036;b.plot(t[take]*1000,voltage[take],label='인가 전압 (PWM)');b.axhline(emf,color='r',label='역기전력 (회전에 의해 발생)');b.set(xlabel='시간 [ms]',ylabel='전압 [V]',ylim=(-1,30));b.legend(fontsize=9)
    elif kind=='foc':
        theta=np.deg2rad(p['rotor']);command=theta+np.deg2rad(p['error'])+np.pi/2 if p['controller'] else np.deg2rad(p['vector']);alpha=p['current']*np.cos(command);beta=p['current']*np.sin(command)
        actual=np.array([[np.cos(theta),np.sin(theta)],[-np.sin(theta),np.cos(theta)]])@np.array([alpha,beta])
        est=theta+np.deg2rad(p['error']);estimated=np.array([[np.cos(est),np.sin(est)],[-np.sin(est),np.cos(est)]])@np.array([alpha,beta])
        result=dict(alpha=alpha,beta=beta,actual_dq=actual,estimated_dq=estimated,torque_Nm=.12*actual[1])
        if a is not None:
            for angle,color,label in [(theta,'g','true d'),(theta+np.pi/2,'b','true q'),(est,'gray','estimated d')]:
                v=p['current']*np.array([np.cos(angle),np.sin(angle)]);a.plot([0,v[0]],[0,v[1]],color=color,label=label)
            a.arrow(0,0,alpha,beta,width=.09,color='orange',length_includes_head=True);a.set(xlim=(-11,11),ylim=(-11,11),title='Current vector in alpha/beta');a.set_aspect('equal');a.legend(fontsize=8)
            b.bar(np.arange(2)-.17,actual,width=.34,label='True');b.bar(np.arange(2)+.17,estimated,width=.34,label='Estimated');b.set(xticks=[0,1],xticklabels=['Id','Iq'],ylabel='Current [A]',title=f"Actual torque {result['torque_Nm']:.3f} Nm");b.legend()
    else:
        result=joint_load(p) if kind=='load' else motor_design(p)
        if a is not None:
            x,z=result['x'],result['z'];force=result['force']
            a.plot([0,x],[0,z],'o-',lw=4,color='#2457c5',label='다리: 무릎 → 발')
            norm=max(np.linalg.norm(force),1);arrow=.13*force/norm
            a.arrow(x,z,*arrow,width=.004,length_includes_head=True,color='#e88900',zorder=4,label='지면이 발에 가하는 힘 방향')
            a.axvline(0,color='gray',ls=':',label='무릎을 지나는 수직 기준선')
            a.annotate('무릎',(0,0),xytext=(-35,-5),textcoords='offset points',fontsize=9)
            a.annotate('발',(x,z),xytext=(8,-10),textcoords='offset points',fontsize=9)
            a.set(xlim=(-.35,.35),ylim=(-.32,.32),xlabel='수평 위치 X [m]',ylabel='높이 Z [m]',title=f"지면 힘 모멘트 {result['joint_torque']:.1f} N·m")
            a.set_aspect('equal');a.legend(loc='upper left',fontsize=8,framealpha=.95)
            a.text(.98,.03,'화살표 길이 ≠ 힘의 크기',transform=a.transAxes,ha='right',fontsize=8,color='#805000')
            if kind=='load':
                bars=b.bar(['지지\n버티기','스윙\n다리 움직이기','착지\n충격 받기'],result['loads'],color=['#2457c5','#218739','#c04c35'])
                b.bar_label(bars,fmt='%.2f',padding=4,fontsize=9)
                b.set(ylabel='무릎 요구 토크 [N·m]',title='동작별 요구 토크 · 중력/관성 포함',ylim=(0,max(result['loads'])*1.2))
                b.text(.98,.95,'각 막대는 별도 동작 조건',transform=b.transAxes,ha='right',va='top',fontsize=8)
            else:
                b.scatter(result['module_rpm'],abs(result['module_torques'])*1.2,s=70,c=['#2457c5','#218739','#c04c35'],label='점: 동작별 요구값 (20% 여유)')
                for i,label in enumerate(['지지','스윙','착지']):b.annotate(label,(result['module_rpm'][i],abs(result['module_torques'][i])*1.2),xytext=(5,5),textcoords='offset points',fontsize=9)
                b.axhline(18,label='정격 토크 18 N·m',color='#2457c5');b.axhline(53,color='#c04c35',ls='--',label='피크 토크 53 N·m');b.axvline(235,color='#218739',ls=':',label='정격 속도 235 rpm')
                b.set(xlim=(0,max(350,max(result['module_rpm'])*1.2)),ylim=(0,max(90,max(abs(result['module_torques']))*1.8)),xlabel='모듈 출력축 속도 [rpm]',ylabel='요구 토크 (20% 여유 포함) [N·m]',title=f"RMS {result['rms']:.1f} N·m | 반사관성 {result['reflected_inertia']:.4f} kg·m²")
                b.legend(fontsize=8,loc='upper left')
    return result


LOAD={'pose':('무릎 아래 다리 각도 [deg]',34.,-70,70),'fx':('수평 지면 힘 [N]',0.,-150,150),'mass':('로봇 질량 [kg]',20.,5,40),'support':('이 다리의 하중 비율',.6,.1,1),'swing':('스윙 시간 [s]',.14,.08,.5)}
DESIGN={**LOAD,'ratio':('외부 감속비 (모듈 내부 9:1 별도)',1.3,.5,4),'stance':('지지 시간 비율 (착지 0.05)',.55,.1,.9)}
FIELDS={
'commutation':{'progress':('통전 단계 (6단계 = 자기장 1회전)',0,0,42),'direction':('통전 순서: 1 정방향 / -1 역방향',1,-1,1),'poles':('극쌍 수 (N·S 자석 쌍의 수)',7,1,14)},
'pwm':{'duty':('PWM 듀티',.5,.05,.95),'resistance':('권선 저항 [ohm]',.2,.1,2),'inductance':('인덕턴스 [H]',.001,.0002,.01),'speed':('지정한 회전 속도 [rad/s]',40.,0,250)},
'foc':{'controller':('1 추정 q축 제어 / 0 고정 전류 방향',1,0,1),'rotor':('실제 회전자 전기각 [deg]',0.,-180,180),'vector':('고정 좌표 전류 방향 [deg]',90.,-180,180),'current':('전류 크기 [A]',2.,.1,10),'error':('추정 회전자 각도 오차 [deg]',0.,-90,90)},
'load':LOAD,'design':DESIGN}

def main():
    p=argparse.ArgumentParser();p.add_argument('kind',choices=FIELDS);args=p.parse_args()
    if args.kind=='foc':
        from foc_lab import FocLab
        FocLab(ROOT).run()
        return
    from lab_ui import Lab
    from matplotlib import rcParams
    rcParams['font.family']='Noto Sans CJK JP'
    rcParams['axes.unicode_minus']=False
    note={'commutation':'전류 경로와 합성 자기장을 바꾸어 보세요. 회전자는 자기장에 정렬된 평형 위치를 표시합니다.', 'pwm':'속도는 직접 지정합니다. 역기전력과 RL 전류 응답을 계산하며, 모터의 가속도는 계산하지 않습니다.', 'foc':'전류 벡터와 실제 회전자 각도의 차이가 토크를 결정합니다. 추정 q축 제어에서는 각도 오차가 실제 전류 방향과 토크를 바꿉니다. 고정 방향 모드에서는 추정 좌표값만 달라집니다.', 'load':'다리 자세와 지면 힘을 바꿔 모멘트 암을 찾습니다. 지지·스윙·착지의 단순 하중 모델입니다.', 'design':'AK10-9 V3 KV60의 정격·피크 값과 요구점을 비교합니다. 이 선은 측정 토크-속도 곡선이 아닙니다. 열·회생 제동 한계는 별도 확인합니다.'}[args.kind]
    titles={'commutation':'8강 1번 · 전류 순서와 모터 회전','pwm':'8강 2번 · PWM과 회전 속도에 따른 전류','load':'8강 4번 · 자세를 바꾸어 무릎 요구 토크 찾기','design':'8강 5번 · 감속비를 바꾸어 구동계 선정하기'}
    lab=Lab(titles[args.kind],FIELDS[args.kind],lambda ax,p:render(args.kind,ax,p),ROOT,note,single_first=args.kind=='commutation')
    if args.kind=='commutation':
        lab.fig.subplots_adjust(left=.07,right=.70,bottom=.10,top=.91,hspace=.55,wspace=1.4)
    lab.run()
if __name__=='__main__':main()
