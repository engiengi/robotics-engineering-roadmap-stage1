"""Real GPU detectors, shared by offline measurement and the ROS inference worker."""
import argparse, hashlib, json, os, platform, time
from pathlib import Path
import cv2
import numpy as np
import torch
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('HF_HOME',str(ROOT/'models/huggingface'))
os.environ.setdefault('YOLO_CONFIG_DIR',str(ROOT/'runtime/yolo'))

def atomic_json(path,data):
    path=Path(path);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2));tmp.replace(path)

class Detectors:
    def __init__(self,device='cuda',grounding=True):
        import ultralytics, transformers
        from ultralytics import YOLO
        from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
        self.device=device;self.loads={};self.models=ROOT/'models';self.models.mkdir(exist_ok=True)
        old=os.getcwd();os.chdir(self.models)
        t=time.perf_counter();self.yolo=YOLO('yolo11n.pt');self.yolo.to(device);self.loads['yolo_s']=time.perf_counter()-t
        os.chdir(old)
        self.grounding=None
        if grounding:
            t=time.perf_counter();model_id='IDEA-Research/grounding-dino-tiny'
            revision='a2bb814dd30d776dcf7e30523b00659f4f141c71'
            self.processor=AutoProcessor.from_pretrained(model_id,revision=revision)
            self.grounding=AutoModelForZeroShotObjectDetection.from_pretrained(model_id,revision=revision,disable_custom_kernels=True).to(device).eval()
            self.loads['grounding_dino_s']=time.perf_counter()-t
        self.metadata={'python':platform.python_version(),'torch':torch.__version__,'torchvision':__import__('torchvision').__version__,
            'cuda':torch.version.cuda,'gpu':torch.cuda.get_device_name() if device=='cuda' else 'CPU','device':device,
            'ultralytics':ultralytics.__version__,'transformers':transformers.__version__,'yolo_weights':'yolo11n.pt',
            'yolo_sha256':hashlib.sha256((self.models/'yolo11n.pt').read_bytes()).hexdigest(),
            'grounding_model':'IDEA-Research/grounding-dino-tiny' if grounding else None,
            'grounding_revision':getattr(self.grounding.config,'_commit_hash',None) if grounding else None,
            'load_seconds':self.loads,'custom_kernels':False,'precision':'float32',
            'memory_scope':'PyTorch process peak allocated; both detector weights resident; excludes Isaac and other processes'}
        atomic_json(ROOT/'results/measurements/model_environment.json',self.metadata)

    def sync(self):
        if self.device=='cuda':torch.cuda.synchronize()

    def detect(self,bgr,model='yolo',prompt='a cup. a bottle. a red block.',track=False,threshold=.25,roi=None):
        if not 0.01<=threshold<=.95:raise ValueError('Threshold must be 0.01..0.95')
        full_shape=bgr.shape;dx=dy=0
        track_context=(model,tuple(roi) if roi is not None else None)
        if track and getattr(self,'track_context',None)!=track_context:
            predictor=getattr(self.yolo,'predictor',None)
            for tracker in getattr(predictor,'trackers',[]):tracker.reset()
        self.track_context=track_context
        if roi is not None:
            if len(roi)!=4:raise ValueError('ROI must be x1,y1,x2,y2')
            x1,y1,x2,y2=map(int,roi)
            if not (0<=x1<x2<=bgr.shape[1] and 0<=y1<y2<=bgr.shape[0]):raise ValueError('ROI outside image')
            bgr=bgr[y1:y2,x1:x2].copy();dx,dy=x1,y1
        self.sync();start=time.perf_counter()
        if self.device=='cuda':torch.cuda.reset_peak_memory_stats()
        if model=='yolo':
            kw=dict(source=bgr,imgsz=640,conf=threshold,iou=.45,device=self.device,verbose=False)
            if track:r=self.yolo.track(**kw,persist=True,tracker='bytetrack.yaml')[0]
            else:r=self.yolo.predict(**kw)[0]
            boxes=[]
            for b in r.boxes:
                row={'xyxy':b.xyxy[0].cpu().tolist(),'score':float(b.conf[0]),'label':r.names[int(b.cls[0])],'class_id':int(b.cls[0])}
                if b.id is not None:row['track_id']=int(b.id[0])
                boxes.append(row)
            times={'preprocess_ms':r.speed['preprocess'],'inference_ms':r.speed['inference'],'postprocess_ms':r.speed['postprocess']}
            input_size=[int(round(bgr.shape[0]*640/max(bgr.shape[:2])/32)*32),640]
        else:
            if self.grounding is None:raise ValueError('Grounding model is not loaded')
            t=time.perf_counter()
            inputs=self.processor(images=Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)),text=prompt,return_tensors='pt',size={'shortest_edge':480,'longest_edge':640}).to(self.device)
            input_size=list(inputs['pixel_values'].shape[-2:]);self.sync();pre=time.perf_counter()-t
            t=time.perf_counter()
            with torch.inference_mode():output=self.grounding(**inputs)
            self.sync();infer=time.perf_counter()-t;t=time.perf_counter()
            result=self.processor.post_process_grounded_object_detection(output,inputs.input_ids,threshold=threshold,text_threshold=.20,target_sizes=[bgr.shape[:2]])[0]
            labels=result.get('text_labels',result.get('labels'))
            boxes=[{'xyxy':b.cpu().tolist(),'score':float(s),'label':str(l),'class_id':-1} for b,s,l in zip(result['boxes'],result['scores'],labels)]
            self.sync();post=time.perf_counter()-t
            times={'preprocess_ms':pre*1000,'inference_ms':infer*1000,'postprocess_ms':post*1000}
        for box in boxes:box['xyxy']=(np.asarray(box['xyxy'])+np.array([dx,dy,dx,dy])).tolist()
        self.sync();total=(time.perf_counter()-start)*1000
        return {'model':model,'prompt':prompt if model!='yolo' else None,'boxes':boxes,'original_size_wh':[full_shape[1],full_shape[0]],'roi':roi,'tensor_size_hw':input_size,
            **times,'total_ms':total,'fps_processing':1000/total,'gpu_peak_allocated_mb':torch.cuda.max_memory_allocated()/1e6 if self.device=='cuda' else None,
            'threshold':threshold,'box_coordinates':'original image pixels xyxy'}

def overlay(bgr,result):
    out=bgr.copy()
    for b in result['boxes']:
        x1,y1,x2,y2=map(int,b['xyxy']);cv2.rectangle(out,(x1,y1),(x2,y2),(30,220,80),2)
        txt=f"{b['label']} {b['score']:.2f}"+(f" ID {b['track_id']}" if 'track_id' in b else '')
        cv2.putText(out,txt,(max(0,x1),max(18,y1-7)),cv2.FONT_HERSHEY_SIMPLEX,.55,(25,25,25),3)
        cv2.putText(out,txt,(max(0,x1),max(18,y1-7)),cv2.FONT_HERSHEY_SIMPLEX,.55,(70,255,110),1)
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--image');p.add_argument('--output',default='results/images/models');p.add_argument('--serve',action='store_true');p.add_argument('--warmup-only',action='store_true');p.add_argument('--yolo-only',action='store_true');p.add_argument('--repeats',type=int,default=20);args=p.parse_args()
    models=Detectors(grounding=not args.yolo_only)
    if args.warmup_only:
        dummy=np.zeros((480,640,3),np.uint8)
        for name in (['yolo'] if args.yolo_only else ['yolo','grounding']):
            r=models.detect(dummy,name);print(name,r,flush=True)
        return
    if args.serve:
        inbox=ROOT/'runtime/inference';inbox.mkdir(exist_ok=True)
        (inbox/'stop').unlink(missing_ok=True)
        atomic_json(inbox/'ready.json',models.metadata)
        while not (inbox/'stop').exists():
            job=inbox/'request.json'
            if not job.exists():time.sleep(.01);continue
            request=json.loads(job.read_text());job.unlink()
            try:
                im=cv2.imread(request['image'])
                if im is None:raise ValueError('Missing input frame')
                r=models.detect(im,request.get('model','yolo'),request.get('prompt','a cup. a bottle. a red block.'),request.get('track',False),request.get('threshold',.25),request.get('roi'))
                r.update({'request_id':request['request_id'],'source_metadata':request.get('metadata',{})})
                atomic_json(inbox/'result.json',r)
            except Exception as exc:atomic_json(inbox/'result.json',{'request_id':request['request_id'],'error':repr(exc)})
        (inbox/'ready.json').unlink(missing_ok=True)
        return
    im=cv2.imread(args.image)
    if im is None:raise ValueError(args.image)
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True);rows=[]
    atomic_json(out/'input_provenance.json',{'source':args.image,'sha256':hashlib.sha256(Path(args.image).read_bytes()).hexdigest(),'warmup_iterations_per_model':3,'measured_iterations_per_model':args.repeats,'timing_clock':'perf_counter; CUDA synchronization at each measured boundary','environment':models.metadata})
    for name in (['yolo'] if args.yolo_only else ['yolo','grounding']):
        warmup=[]
        for _ in range(3):warmup.append(models.detect(im,name))
        atomic_json(out/(name+'_warmup.json'),warmup)
        for i in range(args.repeats):
            r=models.detect(im,name);r['iteration']=i;rows.append(r)
        atomic_json(out/(name+'.json'),r);cv2.imwrite(str(out/(name+'.png')),overlay(im,r));print(name,r,flush=True)
    atomic_json(out/'benchmark_raw.json',rows)
    if not args.yolo_only:
        for i,prompt in enumerate(['a cup.','a bottle.','a red block.','a small object on the table.']):
            r=models.detect(im,'grounding',prompt);atomic_json(out/f'prompt_{i}.json',r);cv2.imwrite(str(out/f'prompt_{i}.png'),overlay(im,r));print(prompt,r['boxes'],flush=True)

if __name__=='__main__':main()
