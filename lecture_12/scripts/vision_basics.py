"""Actual crop classification and instance segmentation; not SAM results."""
import json,os
from pathlib import Path
import cv2,numpy as np
from ultralytics import YOLO
ROOT=Path(__file__).resolve().parents[1];os.chdir(ROOT/'models')
source=ROOT/'results/images/metric_baseline/latest_rgb.png';out=ROOT/'results/images/metric_vision_basics';out.mkdir(parents=True,exist_ok=True)
im=cv2.imread(str(source))
if im is None:raise ValueError(source)
det=YOLO('yolo11n.pt').predict(im,device=0,verbose=False)[0]
cups=[b.xyxy[0].cpu().numpy() for b in det.boxes if det.names[int(b.cls[0])]=='cup']
if not cups:raise RuntimeError('No detected cup available for classification crop')
x1,y1,x2,y2=map(int,cups[0]);crop=im[max(0,y1):min(im.shape[0],y2),max(0,x1):min(im.shape[1],x2)]
cv2.imwrite(str(out/'classification_input_crop.png'),crop)
c=YOLO('yolo11n-cls.pt').predict(crop,device=0,verbose=False)[0]
classification=[{'label':c.names[i],'score':float(c.probs.data[i])} for i in c.probs.top5]
s=YOLO('yolo11n-seg.pt').predict(im,device=0,retina_masks=True,conf=.2,verbose=False)[0]
cv2.imwrite(str(out/'instance_segmentation.png'),s.plot())
rows=[]
if s.masks is not None:
    for i,(mask,b) in enumerate(zip(s.masks.data,s.boxes)):
        m=mask.cpu().numpy().astype(np.uint8);cv2.imwrite(str(out/f'mask_{i}.png'),m*255)
        rows.append({'class':s.names[int(b.cls[0])],'score':float(b.conf[0]),'mask_pixels':int(m.sum()),'mask_file':f'mask_{i}.png'})
(out/'actual_results.json').write_text(json.dumps({'source':str(source.relative_to(ROOT)),'classification_crop_xyxy':[x1,y1,x2,y2],'classification_model':'yolo11n-cls.pt','top5':classification,'segmentation_model':'yolo11n-seg.pt','segmentation':rows,'not_sam3':True},indent=2))
print(classification,rows)
