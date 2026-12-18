"""Reusable desktop experiment window: edit, compare, reset, save."""
import copy
import json
import textwrap
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


def plain(value):
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, np.generic): return value.item()
    if isinstance(value, dict): return {k: plain(v) for k,v in value.items()}
    if isinstance(value, (tuple,list)): return [plain(v) for v in value]
    return value


class Lab:
    def __init__(self, title, fields, render, root, note, single_first=False):
        self.app=tk.Tk(); self.app.title(title); self.app.geometry('1380x900')
        self.fields=fields; self.render=render; self.root=Path(root)
        self.default={k: v[1] for k,v in fields.items()}; self.reference=copy.deepcopy(self.default)
        self.current=copy.deepcopy(self.default); self.playing=False; self.variables={}
        ttk.Label(self.app,text=title,font=('',18,'bold')).pack(pady=8)
        ttk.Label(self.app,text=note,wraplength=1320).pack(padx=15)
        body=ttk.Frame(self.app);body.pack(fill='both',expand=True)
        controls=ttk.Frame(body,padding=10);controls.pack(side='left',fill='y')
        self.compare=tk.BooleanVar(value=not single_first)
        if single_first:
            ttk.Label(controls,text='먼저 한 화면에서 변화를 보세요.\n비교할 때만 아래 항목을 켭니다.',wraplength=230).pack(anchor='w')
            ttk.Checkbutton(controls,text='기준 A와 현재 B 비교',variable=self.compare,command=self.change_layout).pack(anchor='w',pady=8)
        for key,(label,default,*bounds) in fields.items():
            ttk.Label(controls,text=label).pack(anchor='w',pady=(5,0))
            var=tk.StringVar(value=str(default));self.variables[key]=var
            entry=ttk.Entry(controls,textvariable=var,width=29);entry.pack(fill='x')
            entry.bind('<Return>',lambda e:self.update())
            def select_all(event):
                event.widget.selection_range(0,'end')
                event.widget.icursor('end')
                return 'break'
            entry.bind('<Control-a>',select_all)
            entry.bind('<Control-A>',select_all)
            if bounds:
                low,high=bounds[:2]
                def slide(v,k=key,d=default):
                    self.variables[k].set(str(round(float(v))) if isinstance(d,int) else f'{float(v):.4g}')
                scale=ttk.Scale(controls,from_=low,to=high,command=slide);scale.set(float(default));scale.pack(fill='x')
                scale.bind('<ButtonRelease-1>',lambda e:self.update())
        for label,callback in [('변경 적용',self.update),('현재 조건을 A로 고정',self.pin),('처음 조건으로 초기화',self.reset),('PNG · 조건 저장',self.save)]:
            ttk.Button(controls,text=label,command=callback).pack(fill='x',pady=4)
        if 'progress' in fields:
            ttk.Button(controls,text='재생 / 일시정지',command=self.play).pack(fill='x',pady=4)
        self.status=tk.StringVar(value='A: 기준 조건   B: 내가 바꾼 조건')
        ttk.Label(controls,textvariable=self.status,wraplength=230).pack(pady=10)
        self.fig=Figure(figsize=(11,7),dpi=100);self.axes=self.fig.subplots(2,2 if self.compare.get() else 1,squeeze=False)
        self.fig.subplots_adjust(left=.08,right=.98,bottom=.09,top=.92,hspace=.45,wspace=.3)
        self.canvas=FigureCanvasTkAgg(self.fig,master=body);self.canvas.get_tk_widget().pack(fill='both',expand=True)
        self.canvas.get_tk_widget().bind('<Configure>',lambda event:self.app.after_idle(self.fit_canvas),add='+')
        self.app.after(100,self.fit_canvas)
        self.update();self.app.protocol('WM_DELETE_WINDOW',self.close)

    def change_layout(self):
        self.fig.clear()
        self.axes=self.fig.subplots(2,2 if self.compare.get() else 1,squeeze=False)
        self.update()

    def fit_canvas(self):
        widget=self.canvas.get_tk_widget()
        self.fig.set_size_inches(widget.winfo_width()/self.fig.dpi,widget.winfo_height()/self.fig.dpi,forward=False)
        self.canvas.draw_idle()

    def values(self):
        out={}
        for key,(_,default,*bounds) in self.fields.items():
            text=self.variables[key].get()
            value=int(text) if isinstance(default,int) else float(text) if isinstance(default,float) else text
            if isinstance(value,(int,float)):
                if not np.isfinite(value):raise ValueError(f'{key}: 유한한 수를 입력하세요.')
                if bounds and not bounds[0]<=value<=bounds[1]:raise ValueError(f'{key}: {bounds[0]} ~ {bounds[1]}')
            out[key]=value
        return out

    def update(self):
        try:
            current=self.values()
            # Evaluate before clearing so a rejected input leaves the last valid comparison.
            self.render(None,current)
            self.current=current
            if 'progress' in current:self.reference['progress']=current['progress']
            for ax in self.axes.flat: ax.clear()
            self.data={}
            pairs=[('A',self.reference),('B',current)] if self.compare.get() else [('B',current)]
            for col,(name,params) in enumerate(pairs):
                self.data[name]=self.render(self.axes[:,col],params)
                label=('A · 기준 조건' if name=='A' else 'B · 현재 조건') if self.compare.get() else '현재 조건'
                self.axes[0,col].set_title(label+' | '+self.axes[0,col].get_title(),fontsize=11)
            changes=[f'{self.fields[k][0]}: A={self.reference[k]} / B={current[k]}'
                     for k in current if self.reference[k]!=current[k]]
            caption='비교 조건 · '+(' · '.join(changes)+' (그 외 조건 동일)' if changes else 'A와 B의 입력 조건이 같습니다.' if self.compare.get() else '현재 입력 조건')
            self.fig.suptitle('\n'.join(textwrap.wrap(caption,width=95)),fontsize=9,y=.995)
            # Identical numerical axes for A/B; image axes retain pixel coordinates.
            for row in self.axes:
                if not any(ax.images for ax in row):
                    x=(min(ax.get_xlim()[0] for ax in row),max(ax.get_xlim()[1] for ax in row))
                    y=(min(ax.get_ylim()[0] for ax in row),max(ax.get_ylim()[1] for ax in row))
                    for ax in row:ax.set_xlim(x);ax.set_ylim(y)
            self.canvas.draw_idle()
            if self.compare.get():
                same=self.reference==current
                explanation='지금은 A와 B의 조건이 같습니다.\n통전 순서나 극쌍 수를 바꿔 보세요.' if same and 'poles' in current else 'A: 기준 조건 / B: 현재 입력 조건'
                if 'progress' in current:explanation+='\n통전 단계는 두 화면에 함께 적용됩니다.'
            else:
                explanation='입력을 바꾸면 이 화면이 바뀝니다.\nA로 고정 → 비교 켜기 → 조건 변경 순서로 비교하세요.'
            self.status.set(explanation)
        except (ValueError,KeyError,IndexError,OSError) as e:
            self.playing=False;self.status.set(str(e));return False
        return True

    def pin(self):
        if self.update():self.reference=copy.deepcopy(self.current);self.update()
    def reset(self):
        self.playing=False;self.reference=copy.deepcopy(self.default)
        for k,v in self.default.items():self.variables[k].set(str(v))
        self.update()
    def save(self):
        if not self.update():return
        out=self.root/'results'/'interactive'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');out.mkdir(parents=True)
        self.fig.savefig(out/'comparison.png',dpi=140)
        (out/'conditions.json').write_text(json.dumps(plain({'A':self.reference,'B':self.current,'results':self.data}),ensure_ascii=False,indent=2,allow_nan=False))
        self.status.set('저장: '+str(out.relative_to(self.root)))
    def play(self):
        self.playing=not self.playing
        if self.playing:self.tick()
    def tick(self):
        if not self.playing:return
        lo,hi=self.fields['progress'][2:4]
        value=float(self.variables['progress'].get())+(hi-lo)/80
        integer=isinstance(self.fields['progress'][1],int)
        if integer:value=int(self.variables['progress'].get())+1
        self.variables['progress'].set(str(lo if value>hi else int(value) if integer else round(value,3)))
        if self.update():self.app.after(700 if integer else 100,self.tick)
    def close(self):
        self.playing=False
        for token in self.app.tk.call('after','info'):
            self.app.tk.call('after','cancel',token)
        self.app.destroy()
    def run(self):self.app.mainloop()
