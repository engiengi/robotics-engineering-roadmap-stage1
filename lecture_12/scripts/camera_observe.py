"""Inspect a recorded RGB frame and its actual CameraInfo with OpenCV."""
import argparse,json,time
from pathlib import Path
import cv2,numpy as np
p=argparse.ArgumentParser();p.add_argument('mode',choices=['gray','coordinates']);p.add_argument('--folder',required=True);p.add_argument('--duration',type=float,default=0);a=p.parse_args()
root=Path(a.folder);source=sorted(root.glob('frame_*_rgb.png'))[-1]
info=json.loads(source.with_name(source.name.replace('_rgb.png','.json')).read_text());im=cv2.imread(str(source));h,w=im.shape[:2]
if a.mode=='gray':
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY);shown=np.hstack([im,cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)])
    cv2.imwrite(str(root/'gray.png'),gray);title='RGB | grayscale conversion of the same RGB'
else:
    shown=im.copy();fx,fy,cx,cy=info['k'][0],info['k'][4],info['k'][2],info['k'][5]
    u,v=int(w*.59375),int(h*.5625)
    cv2.line(shown,(int(cx),int(cy)),(u,int(cy)),(255,150,0),2);cv2.line(shown,(u,int(cy)),(u,v),(255,150,0),2)
    for pt,label in [((int(cx),int(cy)),f'(cx,cy)=({cx:g},{cy:g})'),((u,v),f'(u,v)=({u},{v})')]:
        cv2.circle(shown,pt,5,(0,0,255),-1);cv2.putText(shown,label,(max(5,pt[0]-150),pt[1]-12 if pt[1]==int(cy) else pt[1]+25),cv2.FONT_HERSHEY_SIMPLEX,.5,(40,40,40),2)
    title=f'{w}x{h} | actual CameraInfo: fx={fx:g}, fy={fy:g}'
    print(f'Actual K: fx={fx:g}, fy={fy:g}, cx={cx:g}, cy={cy:g}')
    print(f'Pixel ({u},{v}): normalized x={(u-cx)/fx:.4f}, y={(v-cy)/fy:.4f}')
    print('Use the matching depth Z for metric X=x*Z, Y=y*Z.')
shown=cv2.copyMakeBorder(shown,45,0,0,0,cv2.BORDER_CONSTANT,value=(24,32,45));cv2.putText(shown,title,(10,28),cv2.FONT_HERSHEY_SIMPLEX,.55,(245,245,245),1)
cv2.imwrite(str(root/(a.mode+'_view.png')),shown);cv2.namedWindow('Camera observation',cv2.WINDOW_NORMAL);cv2.imshow('Camera observation',shown)
started=time.monotonic()
while not a.duration or time.monotonic()-started<a.duration:
    if cv2.waitKey(30)&255 in (27,ord('q')):break
    if cv2.getWindowProperty('Camera observation',cv2.WND_PROP_VISIBLE)<1:break
cv2.destroyAllWindows()
