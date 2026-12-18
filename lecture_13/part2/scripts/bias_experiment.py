"""Inject a known gyro bias into recorded yaw data, estimate it at rest, integrate."""
import argparse,csv,json,math,random,statistics
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

def run(source,output,bias=.02,noise=.002,calibration=1.0,seed=7):
    if not all(math.isfinite(x) for x in [bias,noise,calibration]) or noise<0 or calibration<=0:raise ValueError('Finite bias, nonnegative noise, positive calibration required')
    data=[json.loads(x)['message'] for x in latest_path(source).read_text().splitlines() if x.strip()]
    t=[m['header']['stamp']['sec']+m['header']['stamp']['nanosec']/1e9 for m in data]
    if len(t)<3 or any(b<=a for a,b in zip(t,t[1:])):raise ValueError('Need strictly increasing sensor timestamps')
    t=[x-t[0] for x in t];original=[m['angular_velocity']['z'] for m in data]
    if t[-1]<=calibration:raise ValueError('Calibration interval covers the whole recording')
    rest=[i for i,x in enumerate(t) if x<=calibration]
    if len(rest)<5 or max(abs(original[i]) for i in rest)>.01:raise ValueError('Choose a recording beginning with stationary samples')
    rng=random.Random(seed);measured=[x+bias+rng.gauss(0,noise) for x in original]
    estimate=statistics.mean(measured[i] for i in rest);angles=[0.,0.,0.];rows=[]
    for i,x in enumerate(t):
        if i:
            dt=x-t[i-1]
            for j,values in enumerate([original,measured,[v-estimate for v in measured]]):angles[j]+=(values[i-1]+values[i])*.5*dt
        rows.append(dict(time_s=x,original_rad_s=original[i],biased_rad_s=measured[i],corrected_rad_s=measured[i]-estimate,
                         original_angle_deg=math.degrees(angles[0]),biased_angle_deg=math.degrees(angles[1]),corrected_angle_deg=math.degrees(angles[2])))
    output=new_dir(output)
    with (output/'integration.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    summary=dict(source='recorded ROS IMU with software-injected bias/noise',injected_bias_rad_s=bias,noise_std_rad_s=noise,
                 estimated_bias_rad_s=estimate,calibration_s=calibration,duration_s=t[-1],
                 uncorrected_error_deg=rows[-1]['biased_angle_deg']-rows[-1]['original_angle_deg'],
                 corrected_error_deg=rows[-1]['corrected_angle_deg']-rows[-1]['original_angle_deg'])
    (output/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));return summary
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,default=Path('samples/yaw_imu.jsonl'));p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bias',type=float,default=.02);p.add_argument('--noise',type=float,default=.002);p.add_argument('--calibration',type=float,default=1)
    a=p.parse_args();run(a.input,a.output,a.bias,a.noise,a.calibration)
