"""Replay recorded accelerometer/gyro data; compare gyro integration and gravity correction."""
import argparse,csv,json,math,random
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
from estimate_orientation import Estimator,delta_q,mul,unit,rpy

def calculate(source,bias=.02,noise=.002,tau=.5):
    if not all(math.isfinite(v) for v in [bias,noise,tau]) or noise<0 or tau<=0:
        raise ValueError('Use finite bias, nonnegative noise and positive tau')
    msgs=[json.loads(s)['message'] for s in latest_path(source).read_text().splitlines() if s.strip()]
    t=np.array([m['header']['stamp']['sec']+m['header']['stamp']['nanosec']/1e9 for m in msgs])
    if len(t)<3 or np.any(np.diff(t)<=0) or np.any(np.diff(t)>.25):
        raise ValueError('Need increasing timestamps with gaps below 0.25 s')
    est=Estimator(tau);gyro_q=None;prev=None;rows=[];rng=random.Random(7)
    for i,m in enumerate(msgs):
        a=[m['linear_acceleration'][k] for k in 'xyz']
        g=[m['angular_velocity'][k] for k in 'xyz']
        g[0]+=bias+rng.gauss(0,noise)
        q=est.update(float(t[i]),a,g)
        if q is None:raise ValueError('Begin while stationary with gravity included')
        if gyro_q is None:gyro_q=list(q)
        else:gyro_q=unit(mul(gyro_q,delta_q([(x+y)/2 for x,y in zip(prev,g)],float(t[i]-t[i-1]))))
        prev=g
        row={'time_s':float(t[i]-t[0]),'gyro_roll_deg':math.degrees(rpy(gyro_q)[0]),
             'filtered_roll_deg':math.degrees(rpy(q)[0]),'gyro_x_rad_s':g[0]}
        # Reference is evaluated after the estimator; never used in its update.
        if m.get('orientation_covariance',[0])[0]!=-1:
            gt=unit([m['orientation'][k] for k in 'xyzw'])
            row['reference_roll_deg']=math.degrees(rpy(gt)[0])
        rows.append(row)
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=Path('samples/roll_imu.jsonl'))
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bias',type=float,default=.02);p.add_argument('--noise',type=float,default=.002)
    p.add_argument('--tau',type=float,default=.5)
    args=p.parse_args();rows=calculate(args.input,args.bias,args.noise,args.tau)
    args.output=new_dir(args.output)
    with (args.output/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    last=rows[-1]
    summary={'samples':len(rows),'source':'recorded IMU; software-added gyro X bias and Gaussian noise',
        'bias_rad_s':args.bias,'noise_std_rad_s':args.noise,'seed':7,'tau_s':args.tau,'final':last}
    if 'reference_roll_deg' in last:
        summary['gyro_error_deg']=last['gyro_roll_deg']-last['reference_roll_deg']
        summary['filtered_error_deg']=last['filtered_roll_deg']-last['reference_roll_deg']
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':18,'axes.unicode_minus':False})
    fig,ax=plt.subplots(figsize=(10,6),dpi=180)
    for key,label,col,style in [('gyro_roll_deg','자이로 적분','#db7522','-'),
        ('filtered_roll_deg','상보필터','#1d6ca4','-.'),('reference_roll_deg','기준 자세 (비교용)','#333','--')]:
        if key in rows[0]:ax.plot([r['time_s'] for r in rows],[r[key] for r in rows],label=label,color=col,ls=style,lw=2.7)
    ax.set_xlabel('측정 경과 시간 (s)');ax.set_ylabel('Roll (°)');ax.grid(alpha=.2);ax.legend(loc='upper left')
    ax.set_title('같은 측정값에 오차를 추가한 비교',fontsize=21,pad=14)
    fig.text(.12,.025,f'소프트웨어 추가: 자이로 X 편향 {args.bias:g} rad/s · 노이즈 σ={args.noise:g} rad/s',fontsize=12)
    fig.tight_layout(rect=(0,.06,1,1));fig.savefig(args.output/'comparison.png');plt.close(fig)
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
