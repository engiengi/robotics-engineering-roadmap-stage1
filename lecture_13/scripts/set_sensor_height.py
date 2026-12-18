"""Set the next LiDAR session's mount height; stop the current session first."""
import argparse,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--height',type=float,required=True);p.add_argument('--forward',type=float,default=0);a=p.parse_args()
if not math.isfinite(a.forward) or not 0<=a.forward<=.4:p.error('forward must be 0..0.4 m')
if not math.isfinite(a.height) or not .04<=a.height<=.5:p.error('height must be .04..0.50 m')
status=ROOT/'runtime/sim_status.json'
if status.exists() and (json.loads(status.read_text()).get('ready') or json.loads(status.read_text()).get('state')=='ready'):p.error('Run session.sh stop before changing height')
path=ROOT/'config/lab.json';data=json.loads(path.read_text());old=data['sensor_height_m'];data['sensor_height_m']=a.height;data['sensor_forward_offset_m']=a.forward
path.write_text(json.dumps(data,indent=2)+'\n');print(f'Next session: sensor height {old:.3f} -> {a.height:.3f} m. Forward offset {a.forward:.3f} m. Restart to update sensors AND TF.')
