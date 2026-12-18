"""Direct rotation controls and live native IMU signals."""
import json,time,uuid,fcntl
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from output_paths import new_file,latest_path
ROOT=Path(__file__).resolve().parents[1];runtime=ROOT/'runtime'
lock=(runtime/'live_gui.lock').open('a')
try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:raise SystemExit('An IMU control window is already open.')
app=tk.Tk();app.title('Lecture 13 | Live IMU');app.geometry('1260x930')
axis=tk.StringVar(value='x');speed=tk.DoubleVar(value=15);status=tk.StringVar(value='Connecting to IMU...')
pending=None;closing=False;active=False;current=None;last_rows=[];last_draw=0;direction=0
bar=ttk.Frame(app);bar.pack(fill='x',padx=12,pady=8)
ttk.Label(bar,text='Body axis').pack(side='left')
ttk.Combobox(bar,textvariable=axis,values=['x','y','z'],state='readonly',width=4).pack(side='left',padx=8)
ttk.Label(bar,text='Speed [deg/s]').pack(side='left');ttk.Spinbox(bar,textvariable=speed,from_=1,to=90,increment=5,width=6).pack(side='left',padx=8)
fig=Figure(figsize=(12,7.2),dpi=100);axs=fig.subplots(3,1,sharex=True);lines=[]
for a,ylabel in zip(axs,['Angular velocity [rad/s]','Acceleration + gravity [m/s2]','Integrated gyro [deg]']):
    a.set_ylabel(ylabel);a.grid(alpha=.25);a.axhline(0,color='gray',lw=.6)
    lines.append([a.plot([],[],label='Sensor '+k,ls=ls)[0] for k,ls in zip('XYZ',['-',':','-.'])])
command_lines=[axs[0].plot([],[],label='Command '+k,ls='--',lw=1,alpha=.7)[0] for k in 'XYZ']
for a in axs:a.legend(loc='upper left',ncol=6 if a==axs[0] else 3,fontsize=8)
axs[-1].set_xlabel('Simulation time since run start [s]')
fig.suptitle('Native IMU | body-axis command vs sensor-frame readings\nPer-axis gyro integrals are not Euler orientation angles')
fig.tight_layout(rect=[0,0,1,.94]);canvas=FigureCanvasTkAgg(fig,master=app)
canvas.get_tk_widget().pack(fill='both',expand=True)
ttk.Label(app,textvariable=status,wraplength=1200).pack(fill='x',padx=12,pady=5)

def request(operation,**args):
    global pending
    if pending:return
    token=uuid.uuid4().hex;data={'id':token,'action':'live','operation':operation,**args}
    p=runtime/'request.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(p)
    pending=(token,operation,time.monotonic());status.set('Waiting: '+operation)
def rotate(sign):
    global direction
    try:
        value=float(speed.get())
        if not 1<=value<=90:raise ValueError()
    except (ValueError,tk.TclError):messagebox.showerror('Speed','Choose 1..90 deg/s.');return
    direction=sign;request('rotate',axis=axis.get(),speed_deg_s=value,direction=sign)
def plot_rows(rows):
    if not rows:return
    t=np.array([r['elapsed_sim_s'] for r in rows])
    for group,key in zip(lines,['angular_velocity','linear_acceleration','integrated_angle_deg']):
        values=np.array([r[key] for r in rows])
        for j,line in enumerate(group):line.set_data(t,values[:,j])
    cmd=np.array([r['command_angular_velocity'] for r in rows])
    for j,line in enumerate(command_lines):line.set_data(t,cmd[:,j])
    for a in axs:a.set_autoscaley_on(True);a.set_autoscalex_on(True);a.relim();a.autoscale_view()
    lo,hi=axs[0].get_ylim();axs[0].set_ylim(min(lo,-.1),max(hi,.1))
    lo,hi=axs[2].get_ylim();axs[2].set_ylim(min(lo,-5),max(hi,5))
    canvas.draw_idle()
def save_plot(folder):
    global last_rows
    path=ROOT/folder
    rows=[json.loads(x) for x in (path/'physics.jsonl').read_text().splitlines()]
    plot_rows(rows);canvas.draw();fig.savefig(new_file(path/'live_plot.png'));last_rows=rows
    status.set('Saved: '+folder+' | physics.jsonl, manifest.json, live_plot.png')
def open_latest():
    global current
    try:
        folder=latest_path(ROOT/'results/live01');current=str(folder.relative_to(ROOT));save_plot(current)
    except Exception as exc:messagebox.showerror('Saved run',str(exc))
for text,fn in [('Rotate +',lambda:rotate(1)),('Rotate -',lambda:rotate(-1)),('Stop',lambda:request('stop')),('Reset',lambda:request('reset')),('Save / pause',lambda:request('save')),('New run / resume',lambda:request('begin')),('Open latest',open_latest)]:
    ttk.Button(bar,text=text,command=fn).pack(side='left',padx=3)
def close():
    global closing
    closing=True
    if not pending:request('close')
app.protocol('WM_DELETE_WINDOW',close)
app.bind('<space>',lambda e:request('stop'))
def poll():
    global pending,active,current,last_rows,last_draw
    tmp=runtime/'live_heartbeat.tmp';tmp.write_text(json.dumps({'wall_time':time.time()}));tmp.replace(runtime/'live_heartbeat.json')
    if pending:
        token,op,start=pending
        try:
            reply=json.loads((runtime/'response.json').read_text())
            if reply.get('id')==token:
                pending=None
                if not reply['ok']:status.set('Error: '+reply.get('error',''));closing and app.destroy();return app.after(150,poll)
                result=reply['result']
                if op in ('begin','reset'):active=True;current=result['output_directory'];last_rows=[]
                elif op in ('save','close'):
                    active=False
                    if result.get('samples'):save_plot(result['output_directory'])
                    if op=='close':app.destroy();return
                elif op=='stop':status.set('Stopped; observe gravity components and constant integrated angles.')
        except (FileNotFoundError,json.JSONDecodeError):pass
        if pending and time.monotonic()-start>15:
            pending=None;active=False;status.set('Simulator did not respond. Check the session and start a new run.')
            if closing:app.destroy();return
    if active and time.monotonic()-last_draw>.25:
        try:
            data=json.loads((runtime/'live_telemetry.json').read_text())
            if data['output_directory']==current:
                last_rows=data['rows'];plot_rows(last_rows);last_draw=time.monotonic()
                row=last_rows[-1];status.set(f"{current} | sim {row['elapsed_sim_s']:.2f} s | {data['samples']} samples | gyro {np.round(row['angular_velocity'],3)} rad/s | integral {np.round(row['integrated_angle_deg'],1)} deg"+(' | connection timed out: stopped' if data['heartbeat_expired'] else ''))
        except (FileNotFoundError,json.JSONDecodeError):pass
    if closing and not pending:request('close')
    app.after(100,poll)
request('begin');poll();app.mainloop()
