#!/usr/bin/env python3
"""Open a real saved measurement plot/frame for desktop capture."""
from output_paths import latest_path
import argparse
import cv2
p=argparse.ArgumentParser();p.add_argument('path');p.add_argument('--title',default='Lecture 11 | Measured data')
p.add_argument('--width',type=int,default=1900);p.add_argument('--height',type=int,default=980)
p.add_argument('--x',type=int,default=0);p.add_argument('--y',type=int,default=30);a=p.parse_args()
image=cv2.imread(str(latest_path(a.path)))
if image is None:raise SystemExit('Cannot read image')
cv2.namedWindow(a.title,cv2.WINDOW_NORMAL|cv2.WINDOW_GUI_NORMAL)
cv2.resizeWindow(a.title,a.width,a.height);cv2.moveWindow(a.title,a.x,a.y)
cv2.imshow(a.title,image)
while cv2.getWindowProperty(a.title,cv2.WND_PROP_VISIBLE)>=1:
    cv2.imshow(a.title,image)
    if cv2.waitKey(100)&0xff in (27,ord('q')):break
cv2.destroyAllWindows()
