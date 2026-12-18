"""Controls for live RGB-D and single-photo inference using the running AI worker."""
import json,uuid,time
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from PIL import Image,ImageTk,ImageOps
ROOT=Path(__file__).resolve().parents[1]
app=tk.Tk();app.title('Lecture 12 | Model and text prompt');app.geometry('1080x530')
control=ROOT/'runtime/vision_control.json'
try:current=json.loads(control.read_text())
except (FileNotFoundError,json.JSONDecodeError):current={}
source=tk.StringVar(value='live');model=tk.StringVar(value=current.get('model','grounding'));prompt=tk.StringVar(value=current.get('prompt','a cup.'))
photo=None;photo_name=None;submitted_id=None
samples=ROOT/'samples/photos';sample_names=sorted(p.name for p in samples.glob('*.png'))
mode=ttk.Frame(app);mode.pack(fill='x',padx=16,pady=10)
ttk.Label(mode,text='Input',font=('DejaVu Sans',13)).pack(side='left')
for label,value in [('Live RGB-D','live'),('Photo (pixels only)','photo')]:ttk.Radiobutton(mode,text=label,variable=source,value=value).pack(side='left',padx=10)
choice=tk.StringVar(value=sample_names[0] if sample_names else '')
combo=ttk.Combobox(mode,textvariable=choice,values=sample_names,state='readonly',width=25);combo.pack(side='left',padx=8)
preview=ttk.Label(app);preview.pack(side='bottom',pady=8)
photo_label=tk.StringVar(value='Choose a sample or open your PNG/JPEG photo.')
def select_photo(path):
    global photo,photo_name
    try:
        with Image.open(path) as original:
            im=ImageOps.exif_transpose(original).convert('RGB')
            if im.width*im.height>24000000:raise ValueError('Use a photo of at most 24 megapixels.')
            dest=ROOT/'runtime/photo_inputs';dest.mkdir(parents=True,exist_ok=True)
            photo=dest/(uuid.uuid4().hex+'.png');im.save(photo);dimensions=f'{im.width} x {im.height} px'
            im.thumbnail((380,180));preview.image=ImageTk.PhotoImage(im);preview.configure(image=preview.image)
        photo_name=Path(path).name;source.set('photo');photo_label.set(Path(path).name+' | '+dimensions)
    except Exception as exc:messagebox.showerror('Photo',str(exc))
def open_photo():
    path=filedialog.askopenfilename(initialdir=ROOT,title='Open photo',filetypes=[('Images','*.png *.jpg *.jpeg'),('All files','*')])
    if path:select_photo(path)
combo.bind('<<ComboboxSelected>>',lambda e:select_photo(samples/choice.get()))
ttk.Button(mode,text='Select sample',command=lambda:select_photo(samples/choice.get())).pack(side='left')
ttk.Button(mode,text='Open photo...',command=open_photo).pack(side='left',padx=8)
ttk.Label(app,textvariable=photo_label).pack(anchor='w',padx=20)
row=ttk.Frame(app);row.pack(fill='x',padx=16,pady=10)
ttk.Combobox(row,textvariable=model,values=['yolo','grounding'],state='readonly',width=14,font=('DejaVu Sans',14)).pack(side='left',padx=5)
entry=ttk.Entry(row,textvariable=prompt,font=('DejaVu Sans',16),width=38);entry.pack(side='left',padx=5,fill='x',expand=True)
extra=ttk.Frame(app);extra.pack(fill='x',padx=20,pady=5)
threshold=tk.StringVar(value=str(current.get('threshold',.25)));roi=tk.StringVar(value='')
for label,var,width in [('Threshold 0.01..0.95',threshold,8),('ROI x1,y1,x2,y2 (empty = full)',roi,24)]:
    ttk.Label(extra,text=label).pack(side='left');ttk.Entry(extra,textvariable=var,width=width).pack(side='left',padx=8)
status=tk.StringVar(value='Choose input, model and prompt, then Run inference.')
def apply():
    global submitted_id
    try:
        cutoff=float(threshold.get());region=[int(v.strip()) for v in roi.get().split(',')] if roi.get().strip() else None
        if not .01<=cutoff<=.95 or (region is not None and (len(region)!=4 or not(0<=region[0]<region[2] and 0<=region[1]<region[3]))):raise ValueError('Check threshold and ROI.')
        if source.get()=='photo' and photo is None:raise ValueError('Select or open a photo first.')
        if model.get()=='grounding' and not prompt.get().strip():raise ValueError('Enter a text prompt for Grounding.')
        data={'model':model.get(),'prompt':prompt.get().strip(),'track':source.get()=='live','source':source.get(),'threshold':cutoff,'roi':region,'control_id':uuid.uuid4().hex}
        if source.get()=='photo':data.update(photo=str(photo.relative_to(ROOT)),photo_name=photo_name)
        control.parent.mkdir(parents=True,exist_ok=True);tmp=control.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(control)
        submitted_id=data['control_id']
        status.set('Sent: '+data['source']+' | '+data['model']+' | waiting for actual result')
    except ValueError as exc:messagebox.showerror('Input',str(exc))
ttk.Button(row,text='Run inference',command=apply).pack(side='left',padx=5)
presets=ttk.Frame(app);presets.pack(pady=8)
for text in ['a cup.','a bottle.','a cat.','a plate.','a red block.','a small object on the table.']:
    ttk.Button(presets,text=text,command=lambda t=text:(model.set('grounding'),prompt.set(t),apply())).pack(side='left',padx=5)
ttk.Label(app,text='YOLO: fixed classes, prompt unused. Grounding: text prompt applies. Photo: no depth / robot coordinates.').pack(pady=4)
ttk.Label(app,textvariable=status,wraplength=1030).pack(pady=6)
def poll():
    try:
        r=json.loads((ROOT/'runtime/vision_status.json').read_text());c=json.loads(control.read_text())
        if submitted_id and r.get('control_id')==submitted_id==c.get('control_id'):
            if 'error' in r:status.set('Input error: '+r['error'])
            elif r.get('source')=='photo':status.set(f"Saved: {r['output_directory']} | {len(r['boxes'])} boxes | {r['model']} | {r.get('prompt') or 'fixed classes'}")
            elif time.time()-(ROOT/'runtime/vision_status.json').stat().st_mtime>5:status.set('No recent live result. Check the demo and session.')
            else:status.set(f"LIVE | {r['model']} | sensor time {r['stamp_ns']/1e9:.3f} s")
    except (FileNotFoundError,json.JSONDecodeError):pass
    app.after(400,poll)
app.bind('<Return>',lambda event:apply());entry.focus_set();poll();app.mainloop()
