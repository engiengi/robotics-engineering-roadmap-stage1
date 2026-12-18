"""Exercise real MoveIt services/actions and compare executed goals to Isaac feedback."""
import argparse
import copy
import json
import time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.qos import qos_profile_sensor_data, QoSProfile, DurabilityPolicy, ReliabilityPolicy
from sensor_msgs.msg import JointState
from geometry_msgs.msg import Pose
from shape_msgs.msg import SolidPrimitive
from moveit_msgs.msg import (Constraints, JointConstraint, DisplayTrajectory, CollisionObject, PlanningScene,
                             PlanningSceneComponents, RobotState)
from moveit_msgs.srv import GetMotionPlan, GetPositionFK, GetPositionIK, ApplyPlanningScene, GetPlanningScene, GetStateValidity
from moveit_msgs.action import ExecuteTrajectory
from control_msgs.action import FollowJointTrajectory
from rosidl_runtime_py.convert import message_to_ordereddict
from joint_data import ARM, HOME, rows

class Experiment(Node):
    def __init__(self,args):
        super().__init__('lecture11_moveit_experiment',automatically_declare_parameters_from_overrides=True)
        self.args=args; self.out=Path(args.output);self.out.mkdir(parents=True,exist_ok=True)
        self.state=None;self.state_wall=0.;self.events=[]
        self.create_subscription(JointState,'/isaac_joint_states' if args.official else '/joint_states',self.receive,qos_profile_sensor_data)
        self.service_clients={name:self.create_client(kind,endpoint) for name,kind,endpoint in [
            ('plan',GetMotionPlan,'/plan_kinematic_path'),('fk',GetPositionFK,'/compute_fk'),
            ('ik',GetPositionIK,'/compute_ik'),('scene',ApplyPlanningScene,'/apply_planning_scene'),
            ('get_scene',GetPlanningScene,'/get_planning_scene'),('valid',GetStateValidity,'/check_state_validity')]}
        self.action=ActionClient(self,ExecuteTrajectory,'/execute_trajectory')
        self.controller_action=ActionClient(self,FollowJointTrajectory,'/panda_arm_controller/follow_joint_trajectory')
        self.display=self.create_publisher(DisplayTrajectory,'/display_planned_path',
            QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL,reliability=ReliabilityPolicy.RELIABLE))
    def receive(self,m): self.state=m;self.state_wall=time.monotonic()
    def save(self,name,value):
        if hasattr(value,'get_fields_and_field_types'): value=message_to_ordereddict(value)
        new_file(self.out/f'{name}.json').write_text(json.dumps(value,indent=2))
    def wait(self,future,timeout=90):
        end=time.monotonic()+timeout
        while not future.done() and time.monotonic()<end: rclpy.spin_once(self,timeout_sec=.05)
        if not future.done(): raise TimeoutError('MoveIt response timed out')
        return future.result()
    def call(self,name,req):
        if not self.service_clients[name].wait_for_service(timeout_sec=30): raise TimeoutError(f'{name} service unavailable')
        return self.wait(self.service_clients[name].call_async(req))
    def spin_for(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end: rclpy.spin_once(self,timeout_sec=.02)
    def measured(self):
        if self.state is None or time.monotonic()-self.state_wall>4: raise RuntimeError('Actual joint feedback is missing/stale')
        d=rows(self.state)
        return [d[n]['position'] for n in ARM]
    def robot_state(self):
        state=RobotState();state.joint_state=copy.deepcopy(self.state);state.is_diff=False;return state
    def fk(self,label):
        req=GetPositionFK.Request();req.header.frame_id='panda_link0';req.fk_link_names=['panda_hand'];req.robot_state=self.robot_state()
        result=self.call('fk',req);self.save(label,result)
        if result.error_code.val!=1:raise RuntimeError(f'FK failed {result.error_code.val}')
        return result.pose_stamped[0]
    def plan(self,target,label):
        request=GetMotionPlan.Request();r=request.motion_plan_request
        r.group_name='panda_arm';r.pipeline_id='ompl';r.planner_id='RRTConnectkConfigDefault'
        r.num_planning_attempts=5;r.allowed_planning_time=5.;r.max_velocity_scaling_factor=getattr(self.args,'speed_scale',.18);r.max_acceleration_scaling_factor=.18
        r.start_state=self.robot_state();constraints=Constraints()
        for name,value in zip(ARM,target):
            c=JointConstraint();c.joint_name=name;c.position=float(value);c.tolerance_above=.001;c.tolerance_below=.001;c.weight=1.;constraints.joint_constraints.append(c)
        r.goal_constraints=[constraints]
        self.save(label+'_request',request)
        response=self.call('plan',request).motion_plan_response;self.save(label+'_response',response)
        print(f'PLAN {label}: code={response.error_code.val}, points={len(response.trajectory.joint_trajectory.points)}',flush=True)
        if response.error_code.val==1:
            d=DisplayTrajectory();d.model_id='panda';d.trajectory_start=response.trajectory_start;d.trajectory=[response.trajectory];self.display.publish(d)
        return response
    def execute(self,plan,label,cancel=False):
        if plan.error_code.val!=1:raise RuntimeError('Refusing to execute failed plan')
        client=self.controller_action if cancel else self.action
        if not client.wait_for_server(timeout_sec=30):raise TimeoutError('Execution action unavailable')
        if cancel:
            goal=FollowJointTrajectory.Goal();goal.trajectory=plan.trajectory.joint_trajectory
            # Give the controller a deliberately slow trajectory so cancellation
            # is observed while it is active, independent of renderer speed.
            for point in goal.trajectory.points:
                seconds=(point.time_from_start.sec+point.time_from_start.nanosec*1e-9)*5
                point.time_from_start.sec=int(seconds);point.time_from_start.nanosec=int((seconds-int(seconds))*1e9)
                point.velocities=[v/5 for v in point.velocities]
                point.accelerations=[v/25 for v in point.accelerations]
        else:
            goal=ExecuteTrajectory.Goal();goal.trajectory=plan.trajectory
        handle=self.wait(client.send_goal_async(goal))
        if not handle.accepted:raise RuntimeError('Trajectory execution rejected')
        if cancel:
            self.spin_for(1.)
            cancel_result=self.wait(handle.cancel_goal_async());self.save(label+'_cancel',cancel_result)
        result=self.wait(handle.get_result_async(),timeout=180)
        self.save(label+'_action_result',result.result)
        self.spin_for(.5)
        target=dict(zip(plan.trajectory.joint_trajectory.joint_names,plan.trajectory.joint_trajectory.points[-1].positions))
        q=self.measured();error=max(abs(q[i]-target[n]) for i,n in enumerate(ARM))
        # Drain delayed sensor feedback and require the measured goal, even when
        # the action result arrived before the latest rendered physics state.
        settle_deadline=time.monotonic()+30
        if not cancel and result.result.error_code.val==1:
            while error>.005 and time.monotonic()<settle_deadline:
                self.spin_for(.1)
                q=self.measured();error=max(abs(q[i]-target[n]) for i,n in enumerate(ARM))
        error_code=result.result.error_code if cancel else result.result.error_code.val
        report={'action_status':result.status,'error_code':error_code,
                'action_endpoint':'/panda_arm_controller/follow_joint_trajectory' if cancel else '/execute_trajectory',
                'final_actual':q,'target':target,'max_error_rad':error,'cancel_requested':cancel}
        self.save(label+'_feedback',report);print('EXECUTE',label,report,flush=True)
        if not cancel and (result.result.error_code.val!=1 or error>.035):raise RuntimeError('Execution failed or measured goal not reached')
        if cancel and result.status!=5:raise RuntimeError('Cancellation did not produce canceled action status')
    def box(self,name,xyz,size,remove=False):
        obj=CollisionObject();obj.header.frame_id='panda_link0';obj.id=name
        obj.operation=CollisionObject.REMOVE if remove else CollisionObject.ADD
        if not remove:
            shape=SolidPrimitive();shape.type=SolidPrimitive.BOX;shape.dimensions=list(size)
            pose=Pose();pose.position.x,pose.position.y,pose.position.z=xyz;pose.orientation.w=1.
            obj.primitives=[shape];obj.primitive_poses=[pose]
        req=ApplyPlanningScene.Request();req.scene.is_diff=True;req.scene.world.collision_objects=[obj]
        if not self.call('scene',req).success:raise RuntimeError('Planning scene update failed')
    def validate_path(self,plan,label):
        violations=[]
        if plan.error_code.val!=1: return
        for i,p in enumerate(plan.trajectory.joint_trajectory.points):
            req=GetStateValidity.Request();req.group_name='panda_arm';req.robot_state=self.robot_state()
            mapping=dict(zip(req.robot_state.joint_state.name,req.robot_state.joint_state.position))
            mapping.update(zip(plan.trajectory.joint_trajectory.joint_names,p.positions))
            req.robot_state.joint_state.position=[mapping[n] for n in req.robot_state.joint_state.name]
            result=self.call('valid',req)
            if not result.valid: violations.append(i)
        self.save(label+'_state_validity',{'points_checked':len(plan.trajectory.joint_trajectory.points),'invalid_points':violations})
        if violations:raise RuntimeError('Planned trajectory contains invalid states')
    def run(self):
        end=time.monotonic()+30
        while self.state is None and time.monotonic()<end:rclpy.spin_once(self,timeout_sec=.1)
        initial=self.measured();self.save('initial_state',self.state)
        if self.args.home_only:
            self.execute(self.plan(HOME,'restore_home'),'restore_home')
            self.save('summary',{'success':True,'home_only':True,'final':self.measured()})
            return
        if not self.args.official:
            scene_request=GetPlanningScene.Request()
            scene_request.components.components=PlanningSceneComponents.WORLD_OBJECT_NAMES
            existing={obj.id for obj in self.call('get_scene',scene_request).scene.world.collision_objects}
            for name in ('worktable','red_object','blue_object','yellow_obstacle','failure_test_only'):
                if name in existing:self.box(name,[0.,0.,0.],[1.,1.,1.],remove=True)
        before=self.fk('fk_before')
        ik=GetPositionIK.Request();ik.ik_request.group_name='panda_arm';ik.ik_request.ik_link_name='panda_hand'
        ik.ik_request.pose_stamped=before;ik.ik_request.robot_state=self.robot_state();ik.ik_request.avoid_collisions=True;ik.ik_request.timeout.sec=3
        response=self.call('ik',ik);self.save('ik_solution',response)
        if response.error_code.val!=1:raise RuntimeError(f'IK failed {response.error_code.val}')
        target=np.array(initial)+np.array([.20,0.,0.,0.,0.,0.,.16])
        plan=self.plan(target,'baseline');self.validate_path(plan,'baseline');self.spin_for(2);self.execute(plan,'baseline')
        after=self.fk('fk_after')
        delta=np.linalg.norm([after.pose.position.x-before.pose.position.x,after.pose.position.y-before.pose.position.y,after.pose.position.z-before.pose.position.z])
        self.save('fk_displacement',{'distance_m':float(delta)})
        home=self.plan(initial,'return');self.execute(home,'return')
        if not self.args.official:
            self.box('worktable',[.4,0.,-.035],[1.2,1.,.07])
            self.box('red_object',[.50,-.12,.035],[.07,.07,.07])
            self.box('blue_object',[.50,.13,.035],[.07,.07,.07])
            self.box('yellow_obstacle',[.52,.31,.16],[.12,.12,.32])
            req=GetPlanningScene.Request();req.components.components=PlanningSceneComponents.WORLD_OBJECT_GEOMETRY
            self.save('planning_scene',self.call('get_scene',req))
            plan=self.plan(target,'with_obstacle');self.validate_path(plan,'with_obstacle');self.spin_for(2);self.execute(plan,'with_obstacle')
            self.execute(self.plan(initial,'obstacle_return'),'obstacle_return')
            # Deliberately impossible scene demonstrates a planning failure;
            # this test-only box is labeled separately from physical scene objects.
            self.box('failure_test_only',[0.,0.,.5],[2.,2.,2.])
            failed=self.plan(target,'expected_failure')
            self.box('failure_test_only',[0.,0.,0.],[1.,1.,1.],remove=True)
            if failed.error_code.val==1:raise RuntimeError('Expected collision failure was not detected')
            cancel_plan=self.plan(np.array(initial)+np.array([.5,0,0,0,0,0,.3]),'cancel_trial')
            self.execute(cancel_plan,'cancel_trial',cancel=True)
            self.execute(self.plan(HOME,'restore_home'),'restore_home')
        self.save('summary',{'success':True,'official_example':self.args.official,'initial':initial,'final':self.measured(),'fk_displacement_m':float(delta)})

def main():
    p=argparse.ArgumentParser();p.add_argument('--official',action='store_true');p.add_argument('--home-only',action='store_true');p.add_argument('--output',default='data/moveit_run1')
    args,other=p.parse_known_args();rclpy.init(args=other);node=Experiment(args)
    try:node.run()
    except Exception as e:
        node.save('summary',{'success':False,'error':repr(e)});raise
    finally:node.destroy_node();rclpy.try_shutdown()
if __name__=='__main__':main()
