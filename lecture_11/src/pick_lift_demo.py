"""Plan and execute a contact grasp, lift, transfer and release in Isaac Sim.

The arm uses MoveIt ExecuteTrajectory; the fingers use /gripper_command.
The object remains a free dynamic rigid body throughout the simulation.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import time
import numpy as np
import rclpy
from sensor_msgs.msg import JointState
from geometry_msgs.msg import PoseStamped
from moveit_msgs.msg import AttachedCollisionObject, CollisionObject, AllowedCollisionEntry, PlanningSceneComponents
from moveit_msgs.srv import GetPositionIK, ApplyPlanningScene, GetPlanningScene
from shape_msgs.msg import SolidPrimitive
from geometry_msgs.msg import Pose
from rosidl_runtime_py.convert import message_to_ordereddict
from moveit_experiment import Experiment
from joint_data import ARM

ROOT = Path(__file__).resolve().parents[1]


class PickLift(Experiment):
    def __init__(self, args):
        self.base = new_dir(ROOT / args.output)
        self.base.chmod(0o2775)
        args.output = str(self.base/'moveit')
        args.official = False
        args.home_only = False
        super().__init__(args)
        self.phase = 'ready'
        self.gripper_pub = self.create_publisher(JointState,'/gripper_command',10)
        self.ros_dir = self.base/'ros'
        self.ros_dir.mkdir()
        self.records = (self.ros_dir/'messages.jsonl').open('w')
        self.camera_log=(self.base/'camera.log').open('w')
        self.camera_process=subprocess.Popen([sys.executable,str(ROOT/'scripts/signal_exec.py'),sys.executable,
            str(ROOT/'src/camera_viewer.py'),'--headless','--frames','--output',str(self.base/'camera'),
            '--ros-args','-p','use_sim_time:=true'],stdout=self.camera_log,stderr=subprocess.STDOUT,start_new_session=True)
        self.bag_process=None
        if args.record_bag:
            self.bag_log=(self.base/'rosbag.log').open('w')
            self.bag_process=subprocess.Popen([sys.executable,str(ROOT/'scripts/signal_exec.py'),
                'ros2','bag','record','-o',str(self.base/'rosbag'),'--storage','mcap',
                '/joint_states','/joint_command','/gripper_command','/clock','/tf','/tf_static',
                '/wrist_camera/image_raw','/wrist_camera/camera_info','/display_planned_path',
                '/panda_arm_controller/controller_state'],stdout=self.bag_log,stderr=subprocess.STDOUT,start_new_session=True)
        self.create_subscription(JointState,'/joint_command',self.command,10)
        self.grasp_start = None

    def receive(self,m):
        super().receive(m)
        if hasattr(self,'records'):
            self.record('joint_state',m)

    def record(self,kind,msg,**extra):
        self.records.write(json.dumps({'kind':kind,'phase':self.phase,
            'stamp':msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9,
            'message':message_to_ordereddict(msg) if kind!='image' else {
                'width':msg.width,'height':msg.height,'encoding':msg.encoding,'frame_id':msg.header.frame_id},**extra})+'\n')

    def command(self,m):
        self.record('arm_command',m)

    def sim(self,action,**data):
        runtime=ROOT/'runtime'
        reply=runtime/'sim_response.json'
        reply.unlink(missing_ok=True)
        temp=runtime/'pick_request.tmp'
        temp.write_text(json.dumps({'action':action,**data}))
        temp.chmod(0o664)
        temp.replace(runtime/'sim_request.json')
        end=time.monotonic()+30
        while time.monotonic()<end:
            rclpy.spin_once(self,timeout_sec=.01)
            if reply.exists():
                value=json.loads(reply.read_text())
                if value.get('action')==action:
                    if not value.get('ok'):raise RuntimeError(value)
                    return value
        raise TimeoutError(f'Simulator request {action}')

    def set_phase(self,phase):
        self.phase=phase
        self.sim('phase',phase=phase)
        print('PHASE',phase,flush=True)

    def hold(self,duration,opening=None):
        start=self.get_clock().now().nanoseconds/1e9
        wall=time.monotonic()
        while self.get_clock().now().nanoseconds/1e9-start<duration:
            rclpy.spin_once(self,timeout_sec=.01)
            if time.monotonic()-wall>180:raise TimeoutError('Simulation clock did not progress')
            if opening is not None:
                m=JointState();m.header.stamp=self.get_clock().now().to_msg()
                m.name=['panda_finger_joint1','panda_finger_joint2'];m.position=[opening,opening]
                self.gripper_pub.publish(m)
                self.record('gripper_command',m)

    def target(self,xyz,label):
        req=GetPositionIK.Request();r=req.ik_request
        r.group_name='panda_arm';r.ik_link_name='panda_hand';r.robot_state=self.robot_state()
        r.pose_stamped=PoseStamped();r.pose_stamped.header.frame_id='panda_link0'
        r.pose_stamped.pose.position.x,r.pose_stamped.pose.position.y,r.pose_stamped.pose.position.z=xyz
        r.pose_stamped.pose.orientation=self.orientation
        r.avoid_collisions=True;r.timeout.sec=5
        result=self.call('ik',req);self.save(label+'_ik',result)
        if result.error_code.val!=1:raise RuntimeError(f'IK {label}: {result.error_code.val}')
        mapping=dict(zip(result.solution.joint_state.name,result.solution.joint_state.position))
        return [mapping[n] for n in ARM]

    def move(self,xyz,label):
        self.set_phase(label+'_plan')
        target=self.target(xyz,label)
        plan=self.plan(target,label)
        self.validate_path(plan,label)
        self.hold(.6)
        if self.args.capture_rviz:
            self.capture_rviz(label+'_plan')
        self.set_phase(label)
        self.execute(plan,label)
        self.hold(.4)
        if self.args.capture_rviz:
            self.capture_rviz(label+'_executed')

    def capture_rviz(self,label):
        out=self.base/'rviz';out.mkdir(exist_ok=True)
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','x11grab','-draw_mouse','0',
            '-video_size','1280x860','-i',os.environ.get('DISPLAY',':0')+'+0,40','-frames:v','1',str(out/(label+'.png'))],check=True)

    def allow_grasp(self):
        req=GetPlanningScene.Request();req.components.components=PlanningSceneComponents.ALLOWED_COLLISION_MATRIX
        matrix=self.call('get_scene',req).scene.allowed_collision_matrix
        names=['red_object','panda_leftfinger','panda_rightfinger','panda_hand']
        for name in names:
            if name not in matrix.entry_names:
                matrix.entry_names.append(name)
                for row in matrix.entry_values:row.enabled.append(False)
                row=AllowedCollisionEntry();row.enabled=[False]*len(matrix.entry_names);matrix.entry_values.append(row)
        cube=matrix.entry_names.index('red_object')
        for link in names[1:]:
            i=matrix.entry_names.index(link);matrix.entry_values[cube].enabled[i]=True;matrix.entry_values[i].enabled[cube]=True
        update=ApplyPlanningScene.Request();update.scene.is_diff=True;update.scene.allowed_collision_matrix=matrix
        if not self.call('scene',update).success:raise RuntimeError('Allowed collision update failed')

    def attached(self,attach):
        req=ApplyPlanningScene.Request();req.scene.is_diff=True;req.scene.robot_state.is_diff=True
        obj=AttachedCollisionObject();obj.link_name='panda_hand';obj.touch_links=['panda_hand','panda_leftfinger','panda_rightfinger']
        obj.object.id='red_object';obj.object.header.frame_id='panda_hand'
        obj.object.operation=CollisionObject.ADD if attach else CollisionObject.REMOVE
        if attach:
            shape=SolidPrimitive();shape.type=SolidPrimitive.BOX;shape.dimensions=[.05]*3
            pose=Pose();pose.position.z=.105;pose.orientation.w=1.
            obj.object.primitives=[shape];obj.object.primitive_poses=[pose]
            # MoveIt removes the matching world object when it becomes attached.
            # A second explicit REMOVE would make the combined update fail.
        req.scene.robot_state.attached_collision_objects=[obj]
        if not self.call('scene',req).success:raise RuntimeError('Attached planning geometry update failed')

    def object_xyz(self):
        self.hold(1.1)
        return json.loads((ROOT/'runtime/sim_status.json').read_text())['object_position']

    def run_pick(self):
        end=time.monotonic()+45
        while self.state is None and time.monotonic()<end:rclpy.spin_once(self,timeout_sec=.1)
        self.measured()
        self.hold(.5)
        pick_xy=[.5,-.18]
        if self.args.target_json:
            from visual_target import validate_target
            target_data=json.loads(latest_path(self.args.target_json).read_text())
            pick_xy=validate_target(target_data,self.get_clock().now().nanoseconds/1e9)
            self.save('visual_target',target_data)
        self.orientation=self.fk('home_fk').pose.orientation
        scene_request=GetPlanningScene.Request()
        scene_request.components.components=PlanningSceneComponents.WORLD_OBJECT_NAMES
        existing={obj.id for obj in self.call('get_scene',scene_request).scene.world.collision_objects}
        for name in ['worktable','red_object','blue_object','yellow_obstacle','failure_test_only']:
            if name in existing:self.box(name,[0.,0.,0.],[1.,1.,1.],remove=True)
        self.box('worktable',[.4,0.,-.035],[1.2,1.,.07])
        self.box('red_object',[*pick_xy,.025],[.05]*3)
        self.box('blue_object',[.65,.29,.035],[.07]*3)
        self.box('yellow_obstacle',[.32,.38,.16],[.12,.12,.32])
        self.allow_grasp()
        self.sim('record_start',output=str((self.base/'capture').relative_to(ROOT)))
        self.set_phase('open_gripper');self.hold(1.,.04)
        initial=self.object_xyz()
        self.move([*pick_xy,.34],'approach')
        self.move([*pick_xy,.13],'descend')
        self.set_phase('close_gripper');self.hold(2.,.018)
        self.grasp_start=self.object_xyz()
        self.attached(True)
        self.move([*pick_xy,.43],'lift')
        self.set_phase('hold_lift');self.hold(2.)
        lifted=self.object_xyz()
        if lifted[2]-initial[2]<.20:
            raise RuntimeError(f'Physical grasp failed: cube {initial} -> {lifted}')
        self.move([*self.args.place_xy,.43],'transfer')
        transferred=self.object_xyz()
        if transferred[2]-initial[2]<.20:raise RuntimeError('Cube slipped during transfer')
        self.move([*self.args.place_xy,.13],'lower')
        self.set_phase('release');self.hold(2.,.04)
        self.attached(False)
        placed=self.object_xyz()
        self.box('red_object',placed,[.05]*3)
        self.move([*self.args.place_xy,.35],'retreat')
        self.set_phase('complete');self.hold(2.)
        final=self.object_xyz()
        success=abs(final[2]-.025)<.015 and np.linalg.norm(np.array(final[:2])-self.args.place_xy)<.05
        self.save('pick_lift_summary',{'success':bool(success),'initial_box':initial,'lifted_box':lifted,
            'transferred_box':transferred,'final_box':final,'lift_m':lifted[2]-initial[2],
            'transfer_m':float(np.linalg.norm(np.array(final[:2])-initial[:2])),
            'physical_grasp':'free rigid body, friction contacts; no pose override or fixed joint',
            'ros_camera_directory':'camera', 'ros_messages':'ros/messages.jsonl'})
        self.sim('record_stop')
        if not success:raise RuntimeError('Cube did not settle at the placement target')


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='data/pick_lift/practice01')
    p.add_argument('--target-json',type=Path,help='Use a fresh measured RGB-D target')
    p.add_argument('--place-xy',nargs=2,type=float,default=[.43,.16],help='Drop location in robot base meters; x .35..55, y .08..22')
    p.add_argument('--record-bag',action='store_true')
    p.add_argument('--capture-rviz',action='store_true',help='Capture an RViz window placed at the upper-left of an X11 display')
    args,other=p.parse_known_args();
    if not (.35<=args.place_xy[0]<=.55 and .08<=args.place_xy[1]<=.22):p.error('place-xy must be x .35..55, y .08..22 m')
    rclpy.init(args=other);node=PickLift(args)
    try:node.run_pick()
    except Exception as error:
        node.save('failure',{'phase':node.phase,'error':repr(error)})
        try:node.sim('record_stop')
        except Exception:pass
        raise
    finally:
        for process in (node.camera_process,node.bag_process):
            if process and process.poll() is None:
                os.killpg(process.pid,signal.SIGINT)
                process.wait(timeout=30)
        node.camera_log.close()
        if node.bag_process:node.bag_log.close()
        node.records.close();print('이번 기록:', node.base, flush=True);node.destroy_node();rclpy.try_shutdown()


if __name__=='__main__':main()
