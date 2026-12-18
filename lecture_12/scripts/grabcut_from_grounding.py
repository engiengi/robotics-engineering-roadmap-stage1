"""Classical segmentation initialized by a REAL DINO box, explicitly not SAM."""
import json
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1];source=ROOT/'results/images/metric_baseline';out=ROOT/'results/images/metric_vision_basics';out.mkdir(exist_ok=True)
im=cv2.imread(str(source/'latest_rgb.png'));r=json.loads((ROOT/'results/images/metric_models/grounding.json').read_text())
b=next(b for b in r['boxes'] if 'red block' in b['label']);x1,y1,x2,y2=map(int,b['xyxy']);pad=8
x1=max(0,x1-pad);y1=max(0,y1-pad);x2=min(im.shape[1]-1,x2+pad);y2=min(im.shape[0]-1,y2+pad)
mask=np.zeros(im.shape[:2],np.uint8);bg=np.zeros((1,65),np.float64);fg=bg.copy()
cv2.grabCut(im,mask,(x1,y1,x2-x1,y2-y1),bg,fg,5,cv2.GC_INIT_WITH_RECT)
binary=np.isin(mask,[cv2.GC_FGD,cv2.GC_PR_FGD]);overlay=im.copy();overlay[binary]=(overlay[binary]*.4+np.array([50,220,80])*.6).astype(np.uint8)
cv2.imwrite(str(out/'grounding_grabcut_mask.png'),binary.astype(np.uint8)*255);cv2.imwrite(str(out/'grounding_grabcut_overlay.png'),overlay)
f=sorted(source.glob('frame_*.json'))[-1];depth=np.load(str(f).replace('.json','_depth.npy'));values=depth[binary];values=values[np.isfinite(values)&(values>.05)&(values<3)]
(out/'grabcut_result.json').write_text(json.dumps({'method':'OpenCV GrabCut, 5 iterations, initialized from actual Grounding DINO box','not_sam3':True,'source_model_box':b,'initialization_rect_xywh':[x1,y1,x2-x1,y2-y1],'mask_pixels':int(binary.sum()),'valid_depth_pixels':int(len(values)),'optical_z_median_m':float(np.median(values)),'optical_z_min_m':float(values.min()),'optical_z_max_m':float(values.max()),'depth_source_frame':str(f.relative_to(ROOT))},indent=2))
print('GrabCut pixels',binary.sum(),'median Z',np.median(values))
