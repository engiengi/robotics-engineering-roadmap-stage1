"""Guided Clarke -> Park -> closed-loop FOC motor experiment."""
import csv
import json
import math
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import numpy as np
from matplotlib import rcParams
from matplotlib.figure import Figure
from matplotlib.patches import Circle,Wedge
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from foc_model import Drive,clarke,inverse_clarke,park


class FocLab:
    def __init__(self,root):
        rcParams['font.family']='Noto Sans CJK JP';rcParams['axes.unicode_minus']=False
        self.root=Path(root);self.app=tk.Tk();self.app.title('8강 3번 · Clarke·Park 변환으로 모터 돌리기')
        self.app.geometry('1440x940');self.playing=False;self.timer=None;self.drive=Drive()
        self.phi=tk.DoubleVar(value=90);self.rotor=tk.DoubleVar(value=0);self.follow=tk.BooleanVar(value=False)
        self.target=tk.DoubleVar(value=120);self.load=tk.DoubleVar(value=0);self.limit=tk.DoubleVar(value=4)
        self.status=tk.StringVar(value='1번 탭에서 전류 방향을 바꾸고, 2번 Park → 3번 모터 구동 순서로 진행하세요.')
        ttk.Label(self.app,text='Clarke → Park → 전류 제어 → 모터 회전',font=('',18,'bold')).pack(pady=(8,3))
        ttk.Label(self.app,text='변환은 같은 전류를 다른 좌표로 표현합니다. 전류 제어기가 전압을 바꾸면 모터에 토크가 생깁니다.').pack(pady=(0,8))
        ttk.Label(self.app,textvariable=self.status,wraplength=1380,font=('',10,'bold')).pack(side='bottom',fill='x',padx=12,pady=7)
        self.book=ttk.Notebook(self.app);self.book.pack(fill='both',expand=True,padx=10)
        self.tabs=[];self.figures=[];self.canvases=[];self.axes=[]
        for title in ('1 · Clarke: 3상 → 고정 2축','2 · Park: 회전자 기준으로 보기','3 · FOC: 전압을 제어해 모터 돌리기'):
            tab=ttk.Frame(self.book);self.book.add(tab,text=title);self.tabs.append(tab)
        self.build_clarke();self.build_park();self.build_drive()
        self.book.bind('<<NotebookTabChanged>>',self.tab_changed)
        self.app.protocol('WM_DELETE_WINDOW',self.close)
        self.refresh_transforms();self.draw_drive()

    def figure(self,parent,shape):
        fig=Figure(figsize=(10,5.5),dpi=100);axes=fig.subplots(*shape,squeeze=False)
        fig.subplots_adjust(left=.08,right=.97,top=.89,bottom=.13,wspace=.33,hspace=.62)
        canvas=FigureCanvasTkAgg(fig,master=parent);widget=canvas.get_tk_widget();widget.pack(fill='both',expand=True)
        def fit():
            if widget.winfo_width()>1:
                fig.set_size_inches(widget.winfo_width()/fig.dpi,widget.winfo_height()/fig.dpi,forward=False);canvas.draw_idle()
        widget.bind('<Configure>',lambda event:self.app.after_idle(fit),add='+')
        self.figures.append(fig);self.canvases.append(canvas);self.axes.append(axes)
        return axes

    def explanation(self,parent,text):
        ttk.Label(parent,text=text,wraplength=1350,justify='left',font=('',12)).pack(fill='x',padx=18,pady=12)

    def slider(self,parent,label,var,lo,hi,command):
        ttk.Label(parent,text=label).pack(anchor='w',pady=(7,1))
        ttk.Scale(parent,from_=lo,to=hi,variable=var,command=command).pack(fill='x')

    def presets(self,parent,values,command,suffix='°'):
        row=ttk.Frame(parent);row.pack(fill='x',pady=5)
        for v in values:ttk.Button(row,text=f'{v}{suffix}',width=7,command=lambda x=v:command(x)).pack(side='left',padx=2)

    def set_phi(self,value):
        self.follow.set(False);self.phi.set(value);self.refresh_transforms()

    def set_rotor(self,value):
        self.rotor.set(value);self.refresh_transforms()

    def build_clarke(self):
        tab=self.tabs[0]
        self.explanation(tab,'Clarke 변환: U·V·W 세 상 전류를, 고정된 직교 좌표 α(가로)·β(세로)로 바꿉니다.\n코일을 두 개로 바꾸는 것이 아니라 같은 전류 벡터를 두 숫자로 표현하는 것입니다. 여기서는 U+V+W=0인 3상을 사용합니다.')
        controls=ttk.Frame(tab,padding=12);controls.pack(fill='x')
        ttk.Label(controls,text='먼저 0° → 90° → 180°를 눌러 보세요. 전류 벡터 크기는 2 A입니다.').pack(anchor='w')
        self.slider(controls,'입력 예제: 전류 벡터 방향 [전기각 °]',self.phi,0,360,lambda _:self.set_phi(self.phi.get()))
        self.presets(controls,(0,90,180,270),self.set_phi)
        self.clarke_values=tk.StringVar();ttk.Label(tab,textvariable=self.clarke_values,font=('',12,'bold')).pack(pady=6)
        ttk.Label(tab,text='iα = (2iU − iV − iW)/3     iβ = (iV − iW)/√3     →     다음 탭에서 이 벡터를 회전자 기준으로 봅니다.',font=('',11)).pack(side='bottom',pady=10)
        self.figure(tab,(1,2))

    def build_park(self):
        tab=self.tabs[1]
        self.explanation(tab,'Park 변환: αβ 전류를 회전자 전기각 θe만큼 좌표를 돌려 d·q로 읽습니다.\nd축은 자석 방향, q축은 그에 수직인 방향입니다. 이 영구자석 모터 모델에서는 Iq가 토크를 만들고, Id 목표는 0으로 둡니다.')
        controls=ttk.Frame(tab,padding=12);controls.pack(fill='x')
        self.slider(controls,'회전자 전기각 θe [°] — 이 탭에서는 직접 지정',self.rotor,0,360,self.refresh_transforms)
        self.presets(controls,(0,90,180,270),self.set_rotor)
        ttk.Checkbutton(controls,text='전류 벡터를 q축에 맞춰 함께 회전시키기',variable=self.follow,command=self.refresh_transforms).pack(anchor='w',pady=5)
        self.park_values=tk.StringVar();ttk.Label(tab,textvariable=self.park_values,font=('',12,'bold')).pack(pady=6)
        ttk.Label(tab,text='Id = iα cosθe + iβ sinθe     Iq = −iα sinθe + iβ cosθe\n같이 돌면 αβ 값은 변해도 Id=0, Iq=2 A를 유지할 수 있습니다. 이제 실제 전압 제어로 이 상태를 만듭니다.',justify='center',font=('',11)).pack(side='bottom',pady=10)
        self.figure(tab,(1,2))

    def build_drive(self):
        tab=self.tabs[2]
        self.explanation(tab,'FOC: 측정 전류를 Clarke·Park 변환 → Id·Iq의 목표와 비교 → PI 제어기로 전압 수정 → 역변환·PWM으로 모터에 적용.\nPI는 현재 오차(P)와 누적 오차(I)로 전압을 수정합니다. 바깥쪽 속도 제어기가 Iq 목표를 정합니다. 모터의 각도는 토크·부하·관성으로 계산되며 직접 지정하지 않습니다.')
        flow=ttk.Frame(tab);flow.pack(fill='x',padx=10)
        self.flow_vars=[]
        for index,title in enumerate(('① 측정 → Clarke','② Park → 실제 전류','③ 전류 PI → 전압','④ 역변환 → PWM 듀티','⑤ 모터 → 피드백')):
            frame=ttk.LabelFrame(flow,text=title,padding=6);frame.grid(row=0,column=index,sticky='nsew',padx=3)
            flow.columnconfigure(index,weight=1);var=tk.StringVar();self.flow_vars.append(var)
            ttk.Label(frame,textvariable=var,font=('TkFixedFont',10)).pack(anchor='w')
        body=ttk.Frame(tab);body.pack(fill='both',expand=True)
        controls=ttk.Frame(body,width=270,padding=12);controls.pack(side='left',fill='y');controls.pack_propagate(False)
        self.speed_label=ttk.Label(controls);self.speed_label.pack(anchor='w')
        self.slider(controls,'목표 속도 [rpm]',self.target,-300,300,self.apply_controls)
        self.presets(controls,(0,120,240),lambda v:self.set_control('target',v),'')
        ttk.Button(controls,text='반대 방향 −120 rpm',command=lambda:self.set_control('target',-120)).pack(fill='x',pady=3)
        self.slider(controls,'회전을 방해하는 부하 [N·m]',self.load,0,.4,self.apply_controls)
        self.presets(controls,(0,.15,.3),lambda v:self.set_control('load',v),'')
        self.slider(controls,'Iq 목표 제한 [A]',self.limit,.5,4,self.apply_controls)
        self.control_values=tk.StringVar();ttk.Label(controls,textvariable=self.control_values,wraplength=245).pack(anchor='w',pady=8)
        self.play_button=ttk.Button(controls,text='구동 시작',command=self.play);self.play_button.pack(fill='x',pady=5)
        ttk.Button(controls,text='0.1초 진행',command=self.single_step).pack(fill='x',pady=4)
        ttk.Button(controls,text='처음부터 다시',command=self.reset).pack(fill='x',pady=4)
        ttk.Button(controls,text='화면 · CSV · 조건 저장',command=self.save).pack(fill='x',pady=4)
        ttk.Label(controls,text='보는 순서\n1. 120 rpm으로 가속\n2. 부하 0.15 추가\n3. Iq 증가와 속도 회복\n4. 240 rpm 또는 역회전',wraplength=245).pack(anchor='w',pady=12)
        ttk.Label(controls,text='2극쌍 SPMSM · 24 V\n전기각 = 기계각 × 2\nPWM은 주기 평균 전압으로 적용\n느린 재생 · 아래 시간은 계산 시간',wraplength=245).pack(anchor='w',pady=8)
        self.figure(body,(2,2));self.apply_controls()

    def refresh_transforms(self,*_):
        if self.follow.get():self.phi.set((self.rotor.get()+90)%360)
        phi=math.radians(self.phi.get());theta=math.radians(self.rotor.get())
        uvw=inverse_clarke(2*math.cos(phi),2*math.sin(phi));a,b=clarke(*uvw);d,q=park(a,b,theta)
        self.transform_data={'uvw':uvw,'alpha':a,'beta':b,'id':d,'iq':q,'theta_e_deg':self.rotor.get(),'current_angle_deg':self.phi.get()}
        self.clarke_values.set(f'U {uvw[0]:+.2f} / V {uvw[1]:+.2f} / W {uvw[2]:+.2f} A     →     α {a:+.2f} / β {b:+.2f} A')
        self.park_values.set(f'전류 방향 {self.phi.get():.0f}° · 회전자 {self.rotor.get():.0f}°     →     Id {d:+.2f} / Iq {q:+.2f} A')
        for axes in self.axes[:2]:
            for ax in axes.flat:ax.clear()
        ax=self.axes[0][0,0];ax.bar(['U','V','W'],uvw,color=['#cb4242','#2a945e','#386fbe'])
        ax.set(ylim=(-2.5,2.5),ylabel='상 전류 [A]',title='① 세 코일에서 읽은 전류');ax.axhline(0,color='#999');ax.grid(axis='y',alpha=.2)
        ax=self.axes[0][0,1];self.vector_axes(ax)
        ax.plot([a,a,0],[0,b,b],ls='--',color='#777');self.arrow(ax,a,b,'#e88900','같은 전류 벡터')
        ax.set_title('② Clarke: 고정 αβ 좌표');ax.legend(loc='upper right',fontsize=9)
        ax=self.axes[1][0,0];self.vector_axes(ax)
        for v,color,label in [(theta,'#278744','d축'),(theta+math.pi/2,'#2866ba','q축')]:
            ax.plot([0,2.2*math.cos(v)],[0,2.2*math.sin(v)],color=color)
            ax.text(2.5*math.cos(v),2.5*math.sin(v),label,color=color,ha='center',va='center')
        self.arrow(ax,a,b,'#e88900','전류')
        dp=np.array([math.cos(theta),math.sin(theta)])*d;qp=np.array([-math.sin(theta),math.cos(theta)])*q
        ax.plot([dp[0],a],[dp[1],b],'--',color='#278744');ax.plot([qp[0],a],[qp[1],b],'--',color='#2866ba')
        ax.set_title('① 같은 전류를 회전자 d·q축으로 분해')
        ax=self.axes[1][0,1];ax.bar(['Id · 자석 방향','Iq · 토크 성분'],[d,q],color=['#278744','#2866ba'])
        ax.set(ylim=(-2.5,2.5),ylabel='전류 [A]',title='② Park: 회전자 기준의 두 성분');ax.axhline(0,color='#999');ax.grid(axis='y',alpha=.2)
        for canvas in self.canvases[:2]:canvas.draw_idle()

    def vector_axes(self,ax):
        ax.axhline(0,color='#bbb');ax.axvline(0,color='#bbb');ax.set(xlim=(-3,3),ylim=(-3,3),xlabel='α [A]',ylabel='β [A]');ax.set_aspect('equal')

    def arrow(self,ax,x,y,color,label):
        ax.arrow(0,0,x,y,color=color,width=.05,length_includes_head=True);ax.plot([],[],color=color,label=label,lw=3)

    def set_control(self,name,value):
        getattr(self,name).set(value);self.apply_controls()

    def apply_controls(self,*_):
        self.drive.configure(target_rpm=round(self.target.get()),load=round(self.load.get(),3),current_limit=round(self.limit.get(),2))
        self.control_values.set(f'목표 {self.drive.target_rpm:.0f} rpm\n부하 {self.drive.load:.2f} N·m / Iq 제한 {self.drive.current_limit:.1f} A')
        if len(self.axes)>2:self.draw_drive()

    def draw_drive(self):
        s=self.drive.snapshot();p=self.drive.p
        self.speed_label.configure(text=f'실제 속도: {s["rpm"]:+.1f} rpm')
        texts=[f'iα {s["ialpha"]:+.2f} A\niβ {s["ibeta"]:+.2f} A',
               f'Id {s["id"]:+.2f} / 목표 0 A\nIq {s["iq"]:+.2f} / 목표 {s["iq_target"]:+.2f} A',
               f'Vd {s["vd"]:+.2f} V\nVq {s["vq"]:+.2f} V',
               f'U {s["duty_u"]*100:.0f}% · V {s["duty_v"]*100:.0f}%\nW {s["duty_w"]*100:.0f}%',
               f'속도 {s["rpm"]:+.1f} rpm\n전기각 {math.degrees(s["electrical_angle_rad"])%360:.1f}°']
        for var,text in zip(self.flow_vars,texts):var.set(text)
        for ax in self.axes[2].flat:ax.clear()
        motor,speed,currents,dq=self.axes[2].flat
        angle=math.degrees(s['angle_rad'])%360
        motor.add_patch(Circle((0,0),1.1,fill=False,color='#777',lw=5))
        for k in range(2*p.pole_pairs):
            start=angle+k*180/p.pole_pairs-90/p.pole_pairs
            motor.add_patch(Wedge((0,0),.82,start,start+180/p.pole_pairs,facecolor='#e57b77' if k%2==0 else '#7aafe5',edgecolor='white'))
            center=math.radians(start+90/p.pole_pairs);motor.text(.55*math.cos(center),.55*math.sin(center),'N' if k%2==0 else 'S',ha='center',va='center')
        direction=math.radians(angle);motor.plot([0,.95*math.cos(direction)],[0,.95*math.sin(direction)],color='#222',lw=3)
        motor.scatter([.95*math.cos(direction)],[.95*math.sin(direction)],color='#222',s=30)
        motor.set(xlim=(-1.3,1.3),ylim=(-1.3,1.3),title=f'계산된 모터 회전 · 기계각 {angle:.1f}°',xlabel=f'토크 {s["torque"]:+.3f} N·m / 부하 {s["load_torque"]:+.3f} N·m')
        motor.set_aspect('equal');motor.set_xticks([]);motor.set_yticks([])
        rows=self.drive.history[-2001:];t=np.array([r['time_s'] for r in rows])
        def values(key,subset=rows):return [r[key] for r in subset]
        speed.plot(t,values('target_rpm'),'--',color='#888',label='목표');speed.plot(t,values('rpm'),color='#2769b5',label='실제')
        speed.set(title='속도: 가속 · 부하 변화 · 회복',ylabel='rpm');speed.legend(fontsize=8);speed.grid(alpha=.2)
        recent=[r for r in rows if r['time_s']>=self.drive.time-.3];tc=[r['time_s'] for r in recent]
        for key,color,label in [('iu','#cb4242','U'),('iv','#2a945e','V'),('iw','#386fbe','W')]:currents.plot(tc,values(key,recent),color=color,label=label)
        currents.set(title='측정된 세 상 전류 · 최근 0.3초',ylabel='전류 [A]');currents.legend(ncol=3,fontsize=8);currents.grid(alpha=.2)
        dq.plot(t,values('id'),color='#278744',label='Id');dq.plot(t,values('iq'),color='#2866ba',label='Iq')
        dq.plot(t,values('iq_target'),'--',color='#e88900',label='Iq 목표');dq.axhline(0,color='#aaa',lw=.5)
        dq.set(title='Park 변환 결과 · 실제값과 목표',ylabel='전류 [A]');dq.legend(ncol=3,fontsize=8);dq.grid(alpha=.2)
        for ax in (speed,dq):ax.set(xlim=(max(0,self.drive.time-2),max(2,self.drive.time)),xlabel='시뮬레이션 시간 [s]')
        currents.set(xlim=(max(0,self.drive.time-.3),max(.3,self.drive.time)),xlabel='시뮬레이션 시간 [s]')
        self.canvases[2].draw_idle()
        self.status.set(f'계산 시간 {self.drive.time:.2f} s · 전압→전류→토크→회전→측정으로 되돌아오는 폐루프입니다. PWM 스위칭 리플은 평균 전압으로 단순화했습니다.')

    def pause(self):
        self.playing=False
        if self.timer is not None:self.app.after_cancel(self.timer);self.timer=None
        self.play_button.configure(text='구동 시작 / 계속')

    def play(self):
        if self.playing:self.pause();return
        if self.drive.time>=30:self.status.set('30초 기록을 저장한 뒤 처음부터 다시 시작하세요.');return
        self.playing=True;self.play_button.configure(text='일시정지');self.tick()

    def tick(self):
        self.timer=None
        if not self.playing:return
        self.drive.advance(.01);self.draw_drive()
        if self.drive.time>=30:self.pause();self.status.set('30초 기록 완료. 저장하거나 처음부터 다시 시작하세요.')
        else:self.timer=self.app.after(40,self.tick)

    def single_step(self):
        self.pause()
        if self.drive.time<30:self.drive.advance(min(.1,30-self.drive.time));self.draw_drive()

    def reset(self):
        self.pause();self.drive.reset();self.target.set(120);self.load.set(0);self.limit.set(4);self.apply_controls()

    def tab_changed(self,*_):
        index=self.book.index(self.book.select())
        if index!=2:
            self.pause();self.refresh_transforms();self.status.set('변환 탭은 정지된 예제입니다. 같은 전류 벡터를 αβ와 dq로 표현하는 차이를 확인하세요.')
        else:self.draw_drive()

    def save(self):
        self.pause();self.draw_drive();out=self.root/'results'/'interactive'/datetime.now().strftime('foc_%Y%m%d_%H%M%S_%f');out.mkdir(parents=True)
        self.figures[2].savefig(out/'motor.png',dpi=140)
        self.figures[0].savefig(out/'clarke.png',dpi=140);self.figures[1].savefig(out/'park.png',dpi=140)
        metadata=self.drive.metadata();metadata['transform_example']=self.transform_data;metadata['final_state']=self.drive.snapshot()
        (out/'conditions.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2,allow_nan=False))
        with (out/'trace.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(self.drive.history[0]));writer.writeheader();writer.writerows(self.drive.history)
        self.status.set('저장: '+str(out.relative_to(self.root)));return out

    def close(self):
        self.pause()
        for token in self.app.tk.call('after','info'):self.app.tk.call('after','cancel',token)
        self.app.destroy()

    def run(self):self.app.mainloop()
