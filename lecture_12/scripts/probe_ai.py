import importlib, json, platform
out={'python':platform.python_version()}
for name in ['torch','torchvision','numpy','cv2','PIL','transformers','ultralytics','huggingface_hub']:
    try:
        mod=importlib.import_module(name)
        out[name]={'version':getattr(mod,'__version__',None),'path':mod.__file__}
    except Exception as exc:out[name]={'error':repr(exc)}
import torch
out['gpu']=torch.cuda.get_device_name()
out['cuda']=torch.version.cuda
out['tensor_gpu_test']=(torch.ones(3,device='cuda')*2).cpu().tolist()
print(json.dumps(out,indent=2))
