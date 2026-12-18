"""Click real synchronized RGB-D pixels and inspect camera/base coordinates."""
import argparse,json,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from geometry import deproject,transform_point,sample_depth

def main():
    p=argparse.ArgumentParser();p.add_argument('--sample',type=Path,default=ROOT/'samples/vision_frame');args=p.parse_args()
    import matplotlib.pyplot as plt
    plt.rcParams['keymap.save']=[]
    from matplotlib.image import imread
    meta=json.loads((args.sample/'frame.json').read_text());rgb=imread(args.sample/'rgb.png');depth=np.load(args.sample/'depth.npy');tf=meta['base_from_camera']
    if not meta['stamp_ns']==meta['depth_stamp_ns']==tf['stamp_ns']:raise ValueError('RGB, Depth, TF timestamps must match')
    fig,(a,b)=plt.subplots(1,2,figsize=(13,7));fig.subplots_adjust(bottom=.25)
    a.imshow(rgb);depth_plot=b.imshow(np.ma.masked_invalid(depth),cmap='viridis',vmin=.05,vmax=1.5);a.set_title('Click surface / cup opening');b.set_title('Same captured frame: optical Z [m]')
    fig.colorbar(depth_plot,ax=[a,b],label='Optical Z [m]',shrink=.8,fraction=.03,pad=.03,extend='both')
    for ax in (a,b):ax.set(xlabel='u [pixel]',ylabel='v [pixel]')
    label=fig.text(.08,.07,'Click a pixel. Invalid depth is rejected. S: save clicked points.',fontsize=12);points=[];marks=[]
    def click(event):
        if event.inaxes not in [a,b] or event.xdata is None:return
        u,v=int(round(event.xdata)),int(round(event.ydata))
        try:
            z,_=sample_depth(depth,u,v);camera=deproject(u,v,z,meta['k']);base=transform_point(camera,tf['translation'],tf['quaternion_xyzw'])
            points.append(dict(pixel=[u,v],depth_m=z,camera_xyz_m=camera.tolist(),base_xyz_m=base.tolist(),stamp_ns=meta['stamp_ns']))
            for mark in marks:mark.remove()
            marks[:]=[ax.scatter(u,v,s=100,facecolors='none',edgecolors='r') for ax in [a,b]]
            label.set_text(f'Pixel ({u}, {v}) | optical Z {z:.4f} m\nCamera XYZ {np.round(camera,4)} m\nRobot base XYZ {np.round(base,4)} m | S: save')
        except ValueError as e:label.set_text(str(e))
        fig.canvas.draw_idle()
    def key(event):
        if event.key=='s':
            from datetime import datetime
            out=ROOT/'results/pixel'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');out.mkdir(parents=True)
            (out/'points.json').write_text(json.dumps(points,indent=2));fig.savefig(out/'selection.png');label.set_text('Saved: '+str(out.relative_to(ROOT)));fig.canvas.draw_idle()
    fig.canvas.mpl_connect('button_press_event',click);fig.canvas.mpl_connect('key_press_event',key);plt.show()
if __name__=='__main__':main()
