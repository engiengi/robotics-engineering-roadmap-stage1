"""Display two real inference results without attaching camera depth or robot TF."""
import cv2
import numpy as np

def photo_panel(previous,current):
    panel=np.full((820,1400,3),(27,35,48),np.uint8)
    def text(s,x,y,scale=.6,color=(235,235,235)):
        cv2.putText(panel,s,(x,y),cv2.FONT_HERSHEY_SIMPLEX,scale,color,1,cv2.LINE_AA)
    text('PHOTO | previous vs current inference | image pixels only',20,35,.85)
    for col,item in enumerate([previous,current]):
        x=col*700
        text('A: PREVIOUS' if col==0 else 'B: CURRENT',x+20,75,.75)
        if item is None:
            text('Run another inference to compare two results.',x+20,135);continue
        im,r=item;im=im.copy()
        for box in r['boxes']:
            x1,y1,x2,y2=map(int,box['xyxy']);cv2.rectangle(im,(x1,y1),(x2,y2),(40,220,70),2)
            label=f"{box['label']} {box['score']:.2f}"
            cv2.putText(im,label,(max(0,x1),max(20,y1-4)),cv2.FONT_HERSHEY_SIMPLEX,.5,(10,10,10),3)
            cv2.putText(im,label,(max(0,x1),max(20,y1-4)),cv2.FONT_HERSHEY_SIMPLEX,.5,(80,255,100),1)
        h,w=im.shape[:2];scale=min(660/w,440/h);nw,nh=round(w*scale),round(h*scale)
        panel[100:100+nh,x+20:x+20+nw]=cv2.resize(im,(nw,nh))
        text(r['source_name'][:52],x+20,570)
        text(f"{r['model']} | threshold {r['threshold']:.2f} | {len(r['boxes'])} boxes",x+20,603)
        prompt=r.get('prompt') or 'Fixed COCO classes (text prompt unused)'
        for i in range(0,min(len(prompt),120),58):text(prompt[i:i+58],x+20,636+i//58*25)
        text(f"Inference {r['inference_ms']:.1f} ms | input {w} x {h} px",x+20,705)
        text(r['output_directory'],x+20,738,.54)
    text('Compare labels, scores, missed objects and false positives. No depth or robot coordinates.',20,795,.62)
    return panel
