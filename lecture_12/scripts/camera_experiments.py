"""Run on the experiment host; every trial creates actual ROS sensor recordings."""
import argparse,json,subprocess,time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'scripts/containers.sh'
PREFIX=''

def request(data):
    p=ROOT/'runtime/sim_request.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(p)
    deadline=time.monotonic()+15
    while p.exists() and time.monotonic()<deadline:time.sleep(.1)
    if p.exists():raise TimeoutError(data)

def stop():
    p=ROOT/'runtime/sim_status.json'
    if p.exists() and json.loads(p.read_text()).get('ready'):
        request({'action':'stop'})
        for _ in range(180):
            if not json.loads(p.read_text()).get('ready'):break
            time.sleep(.25)
        else:raise RuntimeError('Simulator did not stop')
        time.sleep(3)

def start(name,width=640,height=480,focal=18,initial=False,sensor_width=24):
    stop();status=ROOT/'runtime/sim_status.json';status.unlink(missing_ok=True)
    log=open(ROOT/'logs'/f'sim_{name}.log','w')
    command=['bash',str(CTL),'sim','--width',str(width),'--height',str(height),'--focal',str(focal),'--sensor-width',str(sensor_width)]
    if not initial:command.append('--reload')
    proc=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    deadline=time.monotonic()+300
    while time.monotonic()<deadline:
        if proc.poll() is not None:raise RuntimeError(f'Simulator exited, see sim_{name}.log')
        if status.exists() and json.loads(status.read_text()).get('ready'):break
        time.sleep(1)
    else:raise TimeoutError(name)
    time.sleep(2)
    return proc

def capture(name,duration=10,interval=2):
    name=PREFIX+name
    out=ROOT/'results/images'/name
    subprocess.run(['bash',str(CTL),'ros','python3','src/rgbd_capture.py','--output','results/images/'+name,'--duration',str(duration),'--interval',str(interval),'--require-tf','--ros-args','-p','use_sim_time:=true'],cwd=ROOT,check=True)
    out=latest_path(out)
    (out/'scene_state.json').write_text((ROOT/'runtime/sim_status.json').read_text())
    print('CAPTURED',name,flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--prefix',default='');p.add_argument('phase',choices=['comparisons','sensors','calibration','lighting','custom']);p.add_argument('--focal',type=float,default=18);p.add_argument('--sensor-width',type=float,default=24);p.add_argument('--width',type=int,default=640);p.add_argument('--height',type=int,default=480);args=p.parse_args()
    if not (6<=args.focal<=50 and 6<=args.sensor_width<=36 and 160<=args.width<=1280 and 120<=args.height<=960):p.error('focal 6..50 mm, sensor-width 6..36 mm, width 160..1280, height 120..960')
    global PREFIX
    PREFIX=args.prefix
    if args.phase=='custom':
        try:
            start('custom',args.width,args.height,args.focal,sensor_width=args.sensor_width);capture('custom')
        finally:start('custom_restored')
    elif args.phase=='comparisons':
        for i,(name,w,h,focal) in enumerate([('baseline',640,480,18),('fov_wide',640,480,12),('fov_narrow',640,480,26),('resolution_320',320,240,18),('resolution_1280',1280,960,18)]):
            start(name,w,h,focal,initial=i==0);capture(name)
        start('baseline_restored');capture('baseline_repeat')
    elif args.phase=='sensors':
        for value in [12,24]:
            start(f'sensor_{value}',sensor_width=value);capture(f'sensor_{value}')
        start('sensor_baseline_restored')
    elif args.phase=='calibration':
        poses=[([.35,-.09,.10],[10,15,0]),([.44,.08,.12],[-15,5,10]),([.32,.07,.16],[20,-15,-10]),
               ([.44,-.06,.22],[-20,-15,15]),([.37,0,.20],[15,25,-15]),([.40,.04,.10],[-25,20,5]),
               ([.32,-.06,.20],[20,0,20]),([.43,.07,.18],[0,-25,-20]),([.37,0,.26],[-15,15,10]),
               ([.36,.07,.12],[25,15,-5]),([.42,-.06,.15],[-10,-20,20]),([.38,.01,.23],[5,5,-15])]
        for i,(position,rotation) in enumerate(poses):
            data={'action':'checkerboard','position':position,'rotation':rotation,'visible':True};request(data);time.sleep(1)
            name=f'calibration/pose_{i:02d}';capture(name,4,1.5)
            (latest_path(ROOT/'results/images'/(PREFIX+name))/'pose.json').write_text(json.dumps(data,indent=2))
        request({'action':'checkerboard','visible':False})
    else:
        for value in [100,600,3000]:
            request({'action':'light','intensity':value});time.sleep(2);capture(f'light_{value}',5)
        request({'action':'light','intensity':600})
if __name__=='__main__':main()
