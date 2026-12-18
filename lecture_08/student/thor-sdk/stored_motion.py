#!/usr/bin/env python3
"""Request one verified PCM motion slot through the manufacturer's real SDK."""
import argparse, dataclasses, gc, json, math, threading, time
from pathlib import Path
import phorce, rclpy
from rclpy.executors import SingleThreadedExecutor
from two_axis import Demo, feedback_problem, write_csv, utc, validate_lesson_axes

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--profile',required=True)
    p.add_argument('--slot',type=int,choices=[7],required=True);p.add_argument('--consent',required=True)
    a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    profile=json.loads(Path(a.profile).read_text());validate_lesson_axes(profile);rclpy.init();d=Demo(profile)
    ex=SingleThreadedExecutor();ex.add_node(d);thread=threading.Thread(target=ex.spin,daemon=True);thread.start()
    result={'started_utc':utc(),'sdk':'367f94015c','actual_measurement':True,'kind':'stored_motion','slot':a.slot}
    robot=None
    try:
        limit=time.monotonic()+8
        while d.latest is None and time.monotonic()<limit:time.sleep(.02)
        why=feedback_problem(d.latest,time.monotonic_ns())
        if why:raise RuntimeError(why)
        if profile.get('hardware_readback_pending', True):raise RuntimeError('Check the PCM profile before motion')
        if d.latest.axis_valid_mask & 5 != 5 or d.latest.axis_oper_mask & 5 != 5:raise RuntimeError('Axes not valid/operational')
        initial={str(i):math.degrees(d.latest.axis[i].position_rad) for i in (0,2)}
        result['initial_deg']=initial;print('INITIAL',initial,flush=True)
        # Slot 07 begins with a verified 2 s zero hold; allow the observed <=15 deg initial adjustment.
        # PCM's saved 50 deg/s limit and axis limits remain unchanged.
        if any(abs(q)>20 for q in initial.values()):raise RuntimeError('Stored motion starts at zero; current pose differs by >20 degrees')
        robot=phorce.connect(domain_id=77)
        catalog=robot.motions();result['catalog']=dataclasses.asdict(catalog)
        if a.slot not in [m.id for m in catalog]:raise RuntimeError('Slot not reported loaded by PCM')
        state=robot.status();result['before']=dataclasses.asdict(state)
        if not state.contract_active or not state.is_fresh or not state.physical_idle or state.recovery_required:raise RuntimeError('Motion window is not ready')
        gc.collect();gc.disable();d.record=True
        result['request_monotonic_ns']=time.monotonic_ns();result['request_utc']=utc()
        print('SDK: robot.play_async(7) -> PCM stored motion SDK_LARGE_0204',flush=True)
        handle=robot.play_async(a.slot)
        deadline=time.monotonic()+45
        while not handle.done:
            if time.monotonic()>deadline:raise RuntimeError('No completion within 45 seconds; use Studio servo OFF / physical E-Stop')
            state=robot.status();m=d.latest
            print(f'slot={state.active_motion_id:02d} state={state.state_name} actual=[{math.degrees(m.axis[0].position_rad):7.2f},{math.degrees(m.axis[2].position_rad):7.2f}] deg',flush=True)
            time.sleep(1)
        answer=handle.wait(timeout=2);result['play_result']=dataclasses.asdict(answer);result['success']=answer.ok
        print('PLAY RESULT',answer.status_name,'ok=',answer.ok,'completed=',answer.completed_count,flush=True)
        time.sleep(.5)
    except Exception as error:
        result['success']=False;result['error']=str(error);print('STOP:',error,flush=True)
    finally:
        d.record=False;gc.enable()
        if robot:robot.close()
        ex.shutdown();thread.join(timeout=2);d.destroy_node();rclpy.shutdown()
        result['finished_utc']=utc();result['feedback_axis_rows']=len(d.feedback_rows)
        write_csv(out/'feedback.csv','monotonic_ns,cycle_seq,rx_echo,applied_seq,adapt_state,status_flags,wkc,axis,loop_cnt,axis_seq,age_ms,valid,stale,oper,fault,position_rad,reference_rad,velocity_rad_s,current_a,bus_v,temp_c,kp,kd',d.feedback_rows)
        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        print('RESULT',json.dumps({'success':result.get('success'),'servo_off_still_required':True}),flush=True)
    return 0 if result.get('success') else 1
if __name__=='__main__':raise SystemExit(main())
