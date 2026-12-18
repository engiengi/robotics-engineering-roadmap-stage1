"""Parameter experiments for attention, gradient descent and action quantization."""
import argparse, json, math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

def experiment(kind,temperature=1.,learning_rate=.1,steps=12,bins=4,value=.8):
    if not all(math.isfinite(v) for v in [temperature,learning_rate,value]) or temperature<=0 or learning_rate<=0 or not 1<=steps<=100 or not 2<=bins<=256 or not -4<=value<=4:
        raise ValueError('Use temperature/lr > 0, steps 1..100, bins 2..256, value -4..4 cm')
    if kind=='attention':
        scores=[1/math.sqrt(2)/temperature,0.];exps=[math.exp(x-max(scores)) for x in scores];w=[x/sum(exps) for x in exps]
        return dict(temperature=temperature,weights=w,output=w,entropy=-sum(x*math.log(x) for x in w if x))
    if kind=='learning':
        w=2.;rows=[]
        for step in range(steps+1):
            y=2*w;loss=(y-6)**2/2
            if not math.isfinite(loss):raise ValueError('Loss overflow: reduce steps or learning rate')
            rows.append(dict(step=step,w=w,prediction=y,loss=loss));w-=learning_rate*(y-6)*2
        return dict(learning_rate=learning_rate,history=rows)
    width=8/bins;index=min(bins-1,int((value+4)/width));restored=-4+(index+.5)*width
    return dict(bins=bins,input_cm=value,bin=index,restored_cm=restored,error_cm=abs(restored-value),worst_case_error_cm=width/2)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=['attention','learning','actions'])
    p.add_argument('--temperature',type=float,default=1);p.add_argument('--learning-rate',type=float,default=.1)
    p.add_argument('--steps',type=int,default=12);p.add_argument('--bins',type=int,default=4);p.add_argument('--value',type=float,default=.8)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=experiment(a.kind,a.temperature,a.learning_rate,a.steps,a.bins,a.value)
    a.output=new_file(a.output)
    with a.output.open('w') as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
