"""Actual preprocessing on a saved camera frame and inverse box verification."""
import json,sys
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from geometry import unletterbox
out=ROOT/'results/images/metric_preprocessing';out.mkdir(exist_ok=True)
bgr=cv2.imread(str(ROOT/'results/images/metric_baseline/latest_rgb.png'));rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
resized=cv2.resize(bgr,(640,640));letterbox=cv2.copyMakeBorder(bgr,80,80,0,0,cv2.BORDER_CONSTANT,value=(114,114,114))
normalized=rgb.transpose(2,0,1).astype(np.float32)/255.
box=json.loads((ROOT/'results/images/metric_models/grounding.json').read_text())['boxes'][0]['xyxy'];mapped=(np.array(box)+[0,80,0,80]).tolist();restored=unletterbox(mapped,(640,480),(640,640));np.testing.assert_allclose(restored,box,atol=1e-6)
for name,im in [('original',bgr),('resize_640_square',resized),('letterbox_640_square',letterbox)]:cv2.imwrite(str(out/(name+'.png')),im)
np.save(out/'normalized_rgb_chw.npy',normalized)
(out/'preprocessing.json').write_text(json.dumps({'source_wh':[640,480],'resize_wh':[640,640],'letterbox_wh':[640,640],'ratio':1.,'padding_ltrb':[0,80,0,80],'original_box':box,'letterbox_box':mapped,'restored_box':restored.tolist(),'max_restoration_error_px':float(np.abs(restored-box).max()),'example_pixel_uv':[467,351],'BGR':bgr[351,467].tolist(),'RGB':rgb[351,467].tolist(),'normalized_RGB':normalized[:,351,467].tolist(),'tensor_shape_CHW':list(normalized.shape),'tensor_dtype':str(normalized.dtype),'normalization_range':[float(normalized.min()),float(normalized.max())]},indent=2))
print('Letterbox box restoration max error:',np.abs(restored-box).max())
