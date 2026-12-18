#!/usr/bin/env python3
"""Actual manufacturer 367f940 ROS SDK: finite position command + acquisition.

Run in the compatible bridge environment. The PCM must already be in mode 2,
with the correct axis mapping and servo enabled by the operator/Studio.
This program never edits PCM zeros, IDs, gains or protection settings.
"""
import argparse, csv, dataclasses, datetime, gc, json, math, signal, threading, time
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import qos_profile_sensor_data, QoSProfile, ReliabilityPolicy
from agx_msgs.msg import PhorceCommand, PhorceFeedback, PhorceAppliedCommand
import phorce
from trajectory import Trajectory


def validate_lesson_axes(profile):
    axes = profile.get('axes', [])
    if [(a.get('wire_axis'), a.get('node_label')) for a in axes] != [(0, '0x02'), (2, '0x04')]:
        raise ValueError('This lesson supports only wire axis 0=0x02 and axis 2=0x04, in that order.')


def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def feedback_problem(m, now_ns, expected=5, require_servo=True):
    if m is None: return 'no feedback'
    if now_ns-m.recv_monotonic_ns > 100_000_000: return 'feedback age >100 ms'
    if m.status_flags & 0x33: return 'PCM veto'
    if ((m.status_flags >> 16) & 0xfff) != expected: return 'axis configuration changed'
    if m.axis_fault_mask & expected: return 'axis fault'
    if require_servo and not m.status_flags & (1 << 12): return 'servo OFF'
    return None

class Demo(Node):
    def __init__(self, profile):
        super().__init__('lesson_two_axis_sdk', enable_rosout=False)
        self.profile=profile; self.latest=None; self.command_rows=[]; self.feedback_rows=[]; self.applied_rows=[]
        self.seq=0; self.error=None; self.seed=None; self.path=None; self.t0=None; self.publishing=False
        self.record=False; self.last_good=0; self.finished=False
        self.pub=self.create_publisher(PhorceCommand,'/phorce_monitor/cmd',QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE))
        self.create_subscription(PhorceFeedback,'/phorce/feedback',self.on_feedback,qos_profile_sensor_data)
        self.create_subscription(PhorceAppliedCommand,'/phorce/applied_command',self.on_applied,qos_profile_sensor_data)
        self.create_timer(1/profile['rate_hz'],self.send)
    def on_feedback(self,m):
        self.latest=m
        if m.axis_valid_mask & 5 == 5 and m.axis_oper_mask & 5 == 5: self.last_good=time.monotonic_ns()
        if not self.record: return
        for a in (0,2):
            x=m.axis[a]
            self.feedback_rows.append([m.recv_monotonic_ns,m.tx_cycle_seq,m.am_rx_seq_echo,m.applied_seq,m.adapt_state,m.status_flags,m.wkc,a,x.loop_cnt,x.axis_seq,x.age_ms,x.valid,x.stale,x.oper,x.fault,x.position_rad,x.pos_ref_echo_rad,x.velocity_rad_s,x.current_a,x.bus_v,x.temp_c,x.kp_echo,x.kd_echo])
    def on_applied(self,m):
        if not self.record:return
        j=0
        for a in range(12):
            if m.axis_mask & (1<<a):
                self.applied_rows.append([m.cycle_monotonic_ns,m.cycle_seq,m.applied_seq,m.adapt_state,m.command_flags,m.verdict,m.reason,a,m.yd_rad[j]])
                j+=1
    def send(self):
        if not self.publishing or self.error:return
        now=time.monotonic_ns()
        why=feedback_problem(self.latest,now)
        if not why and now-self.last_good>100_000_000:why='selected axes invalid >100 ms'
        if why:self.error=why;return
        t=0.0 if self.t0 is None else (now-self.t0)*1e-9
        q=self.seed if self.t0 is None else self.path.sample(t)[0]
        if self.t0 is not None:
            for a,target in zip((0,2),q):
                if abs(math.degrees(self.latest.axis[a].position_rad)-target)>30:
                    self.error='tracking error >30 degrees';return
        msg=PhorceCommand(); self.seq+=1;msg.seq=self.seq;msg.interface_version=PhorceCommand.INTERFACE_VERSION
        msg.stamp=self.get_clock().now().to_msg()
        values=[0.0]*12
        for a,v in zip((0,2),q):values[a]=math.radians(v)
        msg.position_rad=values
        self.pub.publish(msg)
        self.command_rows.append([now,self.seq,t,*q])
        if self.t0 is not None and t>=self.path.duration:self.finished=True


def write_csv(path,header,rows):
    with path.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(header.split(','));w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True);p.add_argument('--profile',default='/lesson/profile.json')
    p.add_argument('--inspect',action='store_true');p.add_argument('--consent',default='')
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    profile=json.loads(Path(args.profile).read_text());validate_lesson_axes(profile);rclpy.init();demo=Demo(profile)
    ex=SingleThreadedExecutor();ex.add_node(demo)
    th=threading.Thread(target=ex.spin,daemon=True);th.start();result={'started_utc':utc(),'sdk':'367f94015c','actual_measurement':True,'profile':profile}
    interrupted=threading.Event()
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda *_:interrupted.set())
    ses=None;started=False
    try:
        deadline=time.monotonic()+8
        while demo.latest is None and time.monotonic()<deadline:time.sleep(.02)
        m=demo.latest
        why=feedback_problem(m,time.monotonic_ns(),require_servo=not args.inspect)
        if why:raise RuntimeError(why)
        if m.axis_valid_mask & 5 != 5 or m.axis_oper_mask & 5 != 5:raise RuntimeError('axes not valid/operational')
        initial={str(a):{'position_deg':math.degrees(m.axis[a].position_rad),'reference_deg':math.degrees(m.axis[a].pos_ref_echo_rad),'current_a':m.axis[a].current_a,'bus_v':m.axis[a].bus_v,'kp':m.axis[a].kp_echo,'kd':m.axis[a].kd_echo} for a in (0,2)}
        result['initial']=initial;print('INITIAL',json.dumps(initial),flush=True)
        if args.inspect:
            result['success']=True;return 0
        if profile.get('hardware_readback_pending', True):raise RuntimeError('Check the PCM profile before motion')
        if not args.consent:raise RuntimeError('Explicit consent record is required')
        for x in initial.values():
            if abs(x['position_deg']-x['reference_deg'])>5:raise RuntimeError('reference differs from actual by >5 degrees')
        demo.seed=[initial[str(a)]['reference_deg'] for a in (0,2)]
        demo.path=Trajectory(profile,dict(zip((0,2),demo.seed)))
        result['duration_s']=demo.path.duration
        ses=phorce.session(domain_id=77)
        before=ses.status().state;result['session_before']=dataclasses.asdict(before)
        if before.active or before.phase!='IDLE':raise RuntimeError('another session is active')
        if before.control_mode!=2 or before.saved_control_mode!=2 or before.control_profile!='MATCH':raise RuntimeError('PCM mode 2 readback is required')
        if not before.start_ready:raise RuntimeError(before.not_ready)
        gc.collect();gc.disable()  # bounded acyclic row buffers; avoid cyclic-GC pauses during acquisition
        demo.record=True;demo.publishing=True
        reply=ses.start(args.consent);result['start_reply']=dataclasses.asdict(reply)
        if not reply.ok:raise RuntimeError(reply.reason+': '+reply.detail)
        started=True
        state=ses.wait_active(reply.state.session_id,timeout=12)
        deadline=time.monotonic()+3
        while not state.applied and time.monotonic()<deadline:
            state=ses.status().state;time.sleep(.05)
        if not state.applied:raise RuntimeError('PCM has not accepted external position input')
        demo.t0=time.monotonic_ns();result['motion_t0_ns']=demo.t0;result['motion_start_utc']=utc()
        print(f'ACTIVE: 0x02 +/-{profile["axes"][0]["amplitude_deg"]} deg, 0x04 +/-{abs(profile["axes"][1]["amplitude_deg"])} deg; {demo.path.duration:.2f} s',flush=True)
        next_print=0
        while not demo.finished:
            if (time.monotonic_ns()-demo.t0)*1e-9 > demo.path.duration+5:raise RuntimeError('trajectory deadline exceeded')
            if not th.is_alive():raise RuntimeError('publisher/feedback executor stopped')
            if interrupted.is_set():raise RuntimeError('interrupted')
            if demo.error:raise RuntimeError(demo.error)
            state=ses.status().state
            if not state.active:raise RuntimeError('session ended: '+state.last_end+' '+state.last_end_text)
            t=(time.monotonic_ns()-demo.t0)*1e-9
            if t>=next_print:
                m=demo.latest;q=demo.path.sample(t)[0]
                print(f't={t:5.1f}s  target=[{q[0]:7.2f},{q[1]:7.2f}] deg  actual=[{math.degrees(m.axis[0].position_rad):7.2f},{math.degrees(m.axis[2].position_rad):7.2f}] deg  input={(m.status_flags>>13)&3}',flush=True)
                next_print=t+1
            time.sleep(.15)
        result['success']=True
        print('TRAJECTORY COMPLETE; requesting session stop',flush=True)
    except Exception as exc:
        result['success']=False;result['error']=str(exc);print('STOP:',str(exc),flush=True)
    finally:
        if ses:
            if started:
                try:
                    reply=ses.stop();result['stop_reply']=dataclasses.asdict(reply)
                    state=ses.wait_idle(timeout=3)
                    if state is None:raise RuntimeError('session stop readback timed out')
                    result['session_after']=dataclasses.asdict(state)
                except Exception as exc:result['stop_error']=str(exc)
            demo.publishing=False;ses.close()
        time.sleep(.5);demo.record=False;gc.enable();ex.shutdown();th.join(timeout=2);demo.destroy_node();rclpy.shutdown()
        result['finished_utc']=utc();result['counts']={'commands':len(demo.command_rows),'feedback_axis_rows':len(demo.feedback_rows),'applied_axis_rows':len(demo.applied_rows)}
        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        write_csv(out/'commands.csv','monotonic_ns,seq,t_s,axis0_deg,axis2_deg',demo.command_rows)
        write_csv(out/'feedback.csv','monotonic_ns,cycle_seq,rx_echo,applied_seq,adapt_state,status_flags,wkc,axis,loop_cnt,axis_seq,age_ms,valid,stale,oper,fault,position_rad,reference_rad,velocity_rad_s,current_a,bus_v,temp_c,kp,kd',demo.feedback_rows)
        write_csv(out/'applied.csv','monotonic_ns,cycle_seq,applied_seq,adapt_state,command_flags,verdict,reason,axis,target_rad',demo.applied_rows)
        print('RESULT',json.dumps({'success':result.get('success'),'counts':result['counts'],'servo_off_still_required':started}),flush=True)
    return 0 if result.get('success') and not result.get('stop_error') else 1
if __name__=='__main__':raise SystemExit(main())
