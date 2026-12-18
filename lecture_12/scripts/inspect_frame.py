"""Inspect a saved RGB-D frame and reproduce the lecture's pixel calculations."""
import argparse
import json
import sys
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from geometry import deproject, transform_point, unletterbox


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample', type=Path, default=Path('samples/vision_frame'))
    parser.add_argument('--output', type=Path, default=Path('results/images/frame_exercise'))
    parser.add_argument('--gui', action='store_true')
    args = parser.parse_args()
    source = args.sample
    meta = json.loads((source / 'frame.json').read_text())
    detections = json.loads((source / 'grounding.json').read_text())
    rgb = cv2.imread(str(source / 'rgb.png'))
    depth = np.load(source / 'depth.npy')
    if rgb is None or rgb.shape[:2] != depth.shape:
        raise ValueError('RGB and Depth must have the same image size')
    if meta['stamp_ns'] != meta['depth_stamp_ns'] or meta['stamp_ns'] != meta['base_from_camera']['stamp_ns']:
        raise ValueError('RGB, Depth and TF must use the same capture time')
    args.output = new_dir(args.output)
    height, width = rgb.shape[:2]
    ratio = min(640 / width, 640 / height)
    resized = cv2.resize(rgb, (round(width * ratio), round(height * ratio)))
    px = round((640 - resized.shape[1]) / 2 - .1)
    py = round((640 - resized.shape[0]) / 2 - .1)
    letter = cv2.copyMakeBorder(resized, py, 640-resized.shape[0]-py,
                              px, 640-resized.shape[1]-px, cv2.BORDER_CONSTANT, value=(114,114,114))
    box = next(b for b in detections['boxes'] if 'red block' in b['label'])
    xyxy = np.asarray(box['xyxy'])
    mapped = xyxy * ratio + [px,py,px,py]
    restored = unletterbox(mapped, (width,height), (640,640))
    u, v = np.rint((xyxy[:2] + xyxy[2:]) / 2).astype(int)
    z = float(depth[v,u])
    camera = deproject(u,v,z,meta['k'])
    tf = meta['base_from_camera']
    base = transform_point(camera,tf['translation'],tf['quaternion_xyzw'])
    x1,y1,x2,y2 = xyxy.astype(int)
    x1,y1 = max(0,x1-8),max(0,y1-8)
    x2,y2 = min(width-1,x2+8),min(height-1,y2+8)
    mask = np.zeros((height,width),np.uint8)
    cv2.setRNGSeed(0)
    cv2.grabCut(rgb,mask,(x1,y1,x2-x1,y2-y1),np.zeros((1,65)),np.zeros((1,65)),5,cv2.GC_INIT_WITH_RECT)
    selected = np.isin(mask,[cv2.GC_FGD,cv2.GC_PR_FGD])
    values = depth[selected & np.isfinite(depth) & (depth>.05) & (depth<3)]
    overlay = rgb.copy()
    overlay[selected] = (overlay[selected]*.4 + np.array([50,220,80])*.6).astype(np.uint8)
    marked = rgb.copy()
    cv2.rectangle(marked,tuple(xyxy[:2].astype(int)),tuple(xyxy[2:].astype(int)),(0,220,0),2)
    cv2.drawMarker(marked,(u,v),(0,230,255),cv2.MARKER_CROSS,16,2)
    for name,frame in [('letterbox',letter),('box',marked),('mask',selected.astype(np.uint8)*255),('overlay',overlay)]:
        cv2.imwrite(str(args.output / (name+'.png')),frame)
    result = {
        'width':width,'height':height,'encoding':meta['rgb_encoding'],
        'stamp_ns':meta['stamp_ns'],'frame_id':meta['frame_id'],
        'letterbox_ratio':ratio,'padding_xy':[px,py],
        'original_box':xyxy.tolist(),'model_box':mapped.tolist(),
        'restored_box':restored.tolist(),
        'max_restoration_error_px':float(np.max(np.abs(restored-xyxy))),
        'score':box['score'],'pixel_uv':[int(u),int(v)],'optical_z_m':z,
        'camera_xyz_m':camera.tolist(),'base_xyz_m':base.tolist(),
        'mask_method':'OpenCV GrabCut','mask_pixels':int(selected.sum()),
        'mask_valid_depth_pixels':int(len(values)),
        'mask_depth_median_m':float(np.median(values)) if len(values) else None,
    }
    (args.output/'result.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    if args.gui:
        cv2.imshow('Lecture 12 | original box / GrabCut mask',np.hstack([marked,overlay]))
        cv2.imshow('Lecture 12 | letterbox 640 x 640',letter)
        cv2.waitKey(0)
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
