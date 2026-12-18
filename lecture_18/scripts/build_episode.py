"""Align recorded RGB with past joint states and next arm commands (joint action space)."""
import argparse,bisect,json,math,shutil
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
ARM=[f'panda_joint{i}' for i in range(1,8)]

def build(run,output,instruction,max_gap=.12,stride=15):
    if not math.isfinite(max_gap) or max_gap<=0 or stride<1 or not instruction.strip():raise ValueError('Positive gap/stride and an instruction are required')
    run=latest_path(run)
    stamps=json.loads((run/'camera/frame_stamps.json').read_text())
    records=[json.loads(x) for x in (run/'ros/messages.jsonl').read_text().splitlines() if x.strip()]
    def select(kind):
        selected=[]
        for r in records:
            if r['kind']!=kind:continue
            m=r['message'];q=dict(zip(m['name'],m['position']))
            if not all(n in q and math.isfinite(q[n]) for n in ARM):continue
            selected.append((float(r['stamp']),[q[n] for n in ARM]))
        return sorted(selected,key=lambda x:x[0])
    states,actions=select('joint_state'),select('arm_command')
    if not states or not actions:raise ValueError('Missing recorded state or command')
    ts=[r[0] for r in states];ta=[r[0] for r in actions];rows=[];skipped=0
    for index in range(0,len(stamps),stride):
        t=stamps[index];si=bisect.bisect_right(ts,t)-1;ai=bisect.bisect_left(ta,t)
        image=run/'camera/frames'/f'{index:06}.jpg'
        if si<0 or ai==len(ta) or t-ts[si]>max_gap or ta[ai]-t>max_gap or not image.is_file():skipped+=1;continue
        rows.append(dict(rgb=f'rgb/{index:06}.jpg',rgb_stamp_s=t,state_stamp_s=ts[si],action_stamp_s=ta[ai],
                         state=states[si][1],action=actions[ai][1],state_age_s=t-ts[si],action_lead_s=ta[ai]-t))
    if not rows:raise ValueError('No aligned samples; check --max-gap and recorded image files')
    output=new_dir(output);(output/'rgb').mkdir()
    for r in rows:shutil.copyfile(run/'camera/frames'/Path(r['rgb']).name,output/r['rgb'])
    summary_path=run/'moveit/pick_lift_summary.json'
    success=json.loads(summary_path.read_text()).get('success') if summary_path.exists() else None
    episode=dict(instruction=instruction,source='recorded ROS joint command and joint state',action_space='absolute_joint_position',
                 joint_names=ARM,units='radian',gripper_included=False,success=success,samples=rows,skipped=skipped,
                 alignment='latest state at/before RGB; first command at/after RGB',split_unit='episode')
    (output/'episode.json').write_text(json.dumps(episode,ensure_ascii=False,indent=2))
    print(f'EPISODE samples={len(rows)} skipped={skipped} shape=[{len(rows)},7] success={success}')
    return episode
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--instruction',required=True);p.add_argument('--max-gap',type=float,default=.12);p.add_argument('--stride',type=int,default=15)
    a=p.parse_args();build(a.run,a.output,a.instruction,a.max_gap,a.stride)
