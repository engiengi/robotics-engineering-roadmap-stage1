"""Draw an ROI on a real saved image and compare a GrabCut foreground mask."""
import argparse,json
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import cv2
import numpy as np
ROOT=Path(__file__).resolve().parents[1]

def segment(image,box):
    h,w=image.shape[:2];x1,y1,x2,y2=box
    if not (0<=x1<x2<w and 0<=y1<y2<h) or x2-x1<3 or y2-y1<3:raise ValueError('이미지 안에서 3픽셀 이상 사각형을 선택하세요.')
    mask=np.zeros((h,w),np.uint8);cv2.setRNGSeed(0)
    cv2.grabCut(image,mask,(x1,y1,x2-x1,y2-y1),np.zeros((1,65)),np.zeros((1,65)),5,cv2.GC_INIT_WITH_RECT)
    return np.isin(mask,[cv2.GC_FGD,cv2.GC_PR_FGD])

def main():
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,default=ROOT/'samples/vision_frame/rgb.png');args=p.parse_args()
    import matplotlib.pyplot as plt
    from matplotlib.widgets import RectangleSelector
    plt.rcParams['keymap.save']=[]
    bgr=cv2.imread(str(latest_path(args.image)))
    if bgr is None:raise ValueError('이미지 파일을 확인하세요.')
    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB);fig,(a,b)=plt.subplots(1,2,figsize=(12,7));fig.subplots_adjust(bottom=.18)
    a.imshow(rgb);a.set_title('Drag a box around one object');out=b.imshow(rgb);b.set_title('Foreground mask from your ROI')
    for ax in (a,b):
        ax.set_xlabel('u [px]');ax.set_ylabel('v [px]')
    status=fig.text(.08,.06,'Rectangle = your input. Foreground mask = GrabCut output. S: save.',fontsize=12);state={}
    def selected(start,end):
        if None in [start.xdata,start.ydata,end.xdata,end.ydata]:return
        x1,x2=sorted([int(start.xdata),int(end.xdata)]);y1,y2=sorted([int(start.ydata),int(end.ydata)])
        try:
            mask=segment(bgr,[x1,y1,x2,y2]);preview=rgb.copy();preview[~mask]=(preview[~mask]*.15).astype(np.uint8);out.set_data(preview);state.update(box=[x1,y1,x2,y2],mask=mask,preview=preview)
            status.set_text(f'ROI {state["box"]} | foreground pixels {int(mask.sum())} | S: save')
        except (ValueError,cv2.error) as e:status.set_text(str(e))
        fig.canvas.draw_idle()
    selector=RectangleSelector(a,selected,useblit=True,button=[1],minspanx=3,minspany=3,spancoords='pixels',interactive=True)
    def save(event):
        if event.key!='s' or not state:return
        from datetime import datetime
        folder=ROOT/'results/segmentation'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');folder.mkdir(parents=True)
        cv2.imwrite(str(folder/'mask.png'),state['mask'].astype(np.uint8)*255);fig.savefig(folder/'comparison.png');(folder/'roi.json').write_text(json.dumps({'box':state['box'],'method':'GrabCut, rectangle initialization'},indent=2));status.set_text('Saved: '+str(folder.relative_to(ROOT)));fig.canvas.draw_idle()
    fig.canvas.mpl_connect('key_press_event',save);plt.show()
if __name__=='__main__':main()
