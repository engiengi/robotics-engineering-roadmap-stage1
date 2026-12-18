"""Compare real MoveIt plans with an identical start state and joint goal."""
import argparse
import copy
import json
import time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import numpy as np
import rclpy
from geometry_msgs.msg import Point
from moveit_msgs.msg import DisplayTrajectory, RobotState, PlanningSceneComponents, AllowedCollisionEntry
from moveit_msgs.srv import GetPositionFK, GetStateValidity, GetPlanningScene, ApplyPlanningScene
from rosidl_runtime_py.set_message import set_message_fields
from visualization_msgs.msg import Marker, MarkerArray

from joint_data import ARM, HOME
from moveit_experiment import Experiment


class SceneDemo(Experiment):
    def __init__(self, args):
        requested = Path(args.output)
        output = latest_path(requested)
        if args.stage in ('scene', 'prepare'):
            output = new_dir(requested)
        elif args.stage in ('compare', 'baseline', 'obstacle'):
            marker = output / ('.' + args.stage + '_started')
            if marker.exists():
                sources = {}
                for name in ('setup.json', 'start_state.json', 'workcell_scene.json'):
                    source = latest_path(output / name)
                    if source.is_file():
                        sources[name] = source.read_bytes()
                output = new_dir(requested)
                for name, content in sources.items():
                    (output / name).write_bytes(content)
            (output / ('.' + args.stage + '_started')).touch()
        args.output = str(output)
        super().__init__(args)
        self.fixed_start = None
        self.markers = self.create_publisher(MarkerArray, '/visualization_marker_array', 5)

    def robot_state(self):
        return copy.deepcopy(self.fixed_start) if self.fixed_start is not None else super().robot_state()

    def box(self, name, xyz, size, remove=False):
        if remove:
            req = GetPlanningScene.Request()
            req.components.components = PlanningSceneComponents.WORLD_OBJECT_NAMES
            if name not in {o.id for o in self.call('get_scene', req).scene.world.collision_objects}:
                return
        return super().box(name, xyz, size, remove=remove)

    def state_at(self, positions):
        state = self.robot_state()
        mapping = dict(zip(state.joint_state.name, state.joint_state.position))
        mapping.update(zip(ARM, positions))
        state.joint_state.position = [mapping[n] for n in state.joint_state.name]
        return state

    def valid(self, positions):
        req = GetStateValidity.Request()
        req.group_name = 'panda_arm'
        req.robot_state = self.state_at(positions)
        return self.call('valid', req).valid

    def hand(self, positions):
        req = GetPositionFK.Request()
        req.header.frame_id = 'panda_link0'
        req.fk_link_names = ['panda_hand']
        req.robot_state = self.state_at(positions)
        reply = self.call('fk', req)
        if reply.error_code.val != 1:
            raise RuntimeError('FK failed')
        p = reply.pose_stamped[0].pose.position
        return [p.x, p.y, p.z]

    def dense_validity(self, plan):
        points = plan.trajectory.joint_trajectory.points
        samples = []
        for a, b in zip(points[:-1], points[1:]):
            count = max(2, int(np.max(np.abs(np.array(a.positions)-b.positions))/.025)+1)
            samples.extend(np.linspace(a.positions, b.positions, count))
        if points:
            samples.append(points[-1].positions)
        invalid = [i for i, q in enumerate(samples) if not self.valid(q)]
        return {'samples': len(samples), 'invalid_samples': invalid}

    def load_setup(self):
        self.fixed_start = RobotState()
        set_message_fields(self.fixed_start, json.loads(latest_path(self.out/'start_state.json').read_text()))
        return json.loads(latest_path(self.out/'setup.json').read_text())

    def workcell_scene(self):
        self.box('worktable', [.4, 0., -.035], [1.2, 1., .07])
        self.box('red_object', [.50, -.12, .035], [.07]*3)
        self.box('blue_object', [.50, .13, .035], [.07]*3)
        self.box('yellow_obstacle', [.52, .31, .16], [.12, .12, .32])
        # The fixed base is mounted on the table. Permit only that contact;
        # keep every moving link's collision checks and existing matrix entries.
        request = GetPlanningScene.Request()
        request.components.components = PlanningSceneComponents.ALLOWED_COLLISION_MATRIX
        matrix = self.call('get_scene', request).scene.allowed_collision_matrix
        self.save('allowed_collisions_before', matrix)
        for name in ('panda_link0', 'worktable'):
            if name not in matrix.entry_names:
                for row in matrix.entry_values:
                    row.enabled.append(False)
                matrix.entry_names.append(name)
                matrix.entry_values.append(AllowedCollisionEntry(enabled=[False]*len(matrix.entry_names)))
        a, b = (matrix.entry_names.index(name) for name in ('panda_link0', 'worktable'))
        matrix.entry_values[a].enabled[b] = True
        matrix.entry_values[b].enabled[a] = True
        update = ApplyPlanningScene.Request()
        update.scene.is_diff = True
        update.scene.allowed_collision_matrix = matrix
        if not self.call('scene', update).success:
            raise RuntimeError('Fixed-base contact update failed')
        request = GetPlanningScene.Request()
        request.components.components = (PlanningSceneComponents.WORLD_OBJECT_GEOMETRY |
                                         PlanningSceneComponents.ALLOWED_COLLISION_MATRIX)
        scene = self.call('get_scene', request)
        expected = {'worktable', 'red_object', 'blue_object', 'yellow_obstacle'}
        if not expected.issubset({obj.id for obj in scene.scene.world.collision_objects}):
            raise RuntimeError('Workcell collision objects are missing')
        self.save('workcell_scene', scene)
        print('SCENE READY: worktable and three objects registered; no motion commanded.', flush=True)

    def prepare(self):
        if (self.out/'setup.json').exists():
            raise RuntimeError('Use a new output folder for a new comparison')
        self.box('planning_demo_obstacle', [0., 0., 0.], [1., 1., 1.], remove=True)
        self.workcell_scene()
        start = list(HOME[:7]);start[0] = -.75
        self.fk('prepare_before_fk')
        plan = self.plan(start, 'prepare')
        self.validate_path(plan, 'prepare')
        self.execute(plan, 'prepare')
        self.fk('prepare_after_fk')
        self.fixed_start = super().robot_state()
        self.save('start_state', self.fixed_start)
        start = self.measured();target = start.copy();target[0] = .75
        middle = (np.array(start)+target)/2
        center = self.hand(middle)
        center[2] -= .08
        center=(np.asarray(center)+np.asarray(self.args.obstacle_offset)).tolist()
        setup = {'start': start, 'target': target, 'box_center': center,
                 'box_size': [self.args.obstacle_size]*3, 'frame': 'panda_link0',
                 'planner': 'RRTConnectkConfigDefault', 'executed_comparison': False}
        self.save('setup', setup)
        print('PREPARED: same start and goal stored. Comparison plans are previews.', flush=True)

    def set_obstacle(self, setup, enabled):
        self.box('planning_demo_obstacle', setup['box_center'], setup['box_size'], remove=not enabled)
        self.spin_for(.5)

    def preview_status(self, setup, label, status):
        marker=Marker();marker.header.frame_id='panda_link0';marker.ns='path_condition';marker.id=0
        marker.type=Marker.TEXT_VIEW_FACING;marker.action=Marker.ADD;marker.pose.orientation.w=1.
        marker.pose.position=Point(x=.35,y=-.15,z=1.03);marker.scale.z=.027
        marker.scale.x=marker.scale.y=.025
        marker.color.r=1.;marker.color.g=.85;marker.color.b=.2;marker.color.a=1.
        obstacle='absent' if label=='baseline' else f"side {setup['box_size'][0]:.2f} m"
        center=', '.join(f'{value:.2f}' for value in setup['box_center'])
        marker.text=(f'{label.upper()} | no current preview\n'
                     f'Extra obstacle: {obstacle}; center XYZ [{center}] m\n'+status)
        self.display.publish(DisplayTrajectory())
        self.markers.publish(MarkerArray(markers=[Marker(action=Marker.DELETEALL)]))
        self.spin_for(.2)
        for _ in range(3):
            self.markers.publish(MarkerArray(markers=[marker]))
            self.spin_for(.1)

    def compare(self, stage):
        setup = self.load_setup()
        labels = ['baseline', 'obstacle'] if stage == 'compare' else [stage]
        for label in labels:
            self.set_obstacle(setup, label == 'obstacle')
            self.preview_status(setup,label,'Checking start and goal')
            endpoints={'start_valid':self.valid(setup['start']),'goal_valid':self.valid(setup['target'])}
            self.save(label+'_endpoint_validity',endpoints)
            if not all(endpoints.values()):
                self.preview_status(setup,label,f"Collision-free start: {endpoints['start_valid']}; goal: {endpoints['goal_valid']}")
                raise RuntimeError('Start and goal must both be collision-free')
            plan = self.plan(setup['target'], label)
            if plan.error_code.val != 1:
                self.preview_status(setup,label,f'Planning failed: error code {plan.error_code.val}')
                raise RuntimeError(f'{label}: planning failed ({plan.error_code.val})')
            checked = self.dense_validity(plan)
            self.save(label+'_dense_validity', checked)
            if checked['invalid_samples']:
                self.preview_status(setup,label,'Rejected: planned path contains collisions')
                raise RuntimeError('A planned segment is in collision')
            if label == 'obstacle' and (self.out/'baseline_response.json').exists():
                from moveit_msgs.msg import MotionPlanResponse
                baseline = MotionPlanResponse()
                set_message_fields(baseline, json.loads(latest_path(self.out/'baseline_response.json').read_text()))
                old_check = self.dense_validity(baseline)
                self.save('baseline_with_obstacle_validity', old_check)
                if not old_check['invalid_samples']:
                    self.preview_status(setup,label,'Original path is not blocked; choose a new comparison')
                    raise RuntimeError('This obstacle did not block the original path')
            self.show(label)

    def show(self, label):
        from moveit_msgs.msg import MotionPlanResponse
        plan = MotionPlanResponse()
        set_message_fields(plan, json.loads(latest_path(self.out/(label+'_response.json')).read_text()))
        if plan.error_code.val != 1 or not plan.trajectory.joint_trajectory.points:
            raise RuntimeError(f'{label}: no successful trajectory to show; inspect error_code.val and points')
        checked_path = self.out/(label+'_dense_validity.json')
        if not checked_path.is_file():
            raise RuntimeError(f'{label}: run compare and verify the path before show')
        checked = json.loads(latest_path(checked_path).read_text())
        if not checked.get('samples', 0) or checked.get('invalid_samples') != []:
            raise RuntimeError(f'{label}: path validation did not pass')
        if label == 'obstacle' and (self.out/'baseline_response.json').exists():
            blocked_path = self.out/'baseline_with_obstacle_validity.json'
            if not blocked_path.is_file() or not json.loads(latest_path(blocked_path).read_text()).get('invalid_samples'):
                raise RuntimeError('This obstacle did not block the original path; inspect the comparison before show')
        line = Marker();line.header.frame_id = 'panda_link0';line.ns = 'planned_hand_path';line.id = 0
        line.type = Marker.LINE_STRIP;line.action = Marker.ADD;line.pose.orientation.w = 1.
        line.scale.x = .007;line.color.a = 1.
        line.color.r, line.color.g, line.color.b = (.95, .55, .08) if label == 'obstacle' else (.10, .75, .95)
        for p in plan.trajectory.joint_trajectory.points:
            x,y,z = self.hand(p.positions)
            line.points.append(Point(x=x,y=y,z=z))
        markers=[line]
        for i,(name,point) in enumerate([('Start',line.points[0]),('Goal',line.points[-1])],1):
            dot=Marker();dot.header.frame_id='panda_link0';dot.ns='path_endpoints';dot.id=i
            dot.type=Marker.SPHERE;dot.action=Marker.ADD;dot.pose.position=copy.deepcopy(point)
            dot.pose.orientation.w=1.;dot.scale.x=dot.scale.y=dot.scale.z=.025
            dot.color.a=1.;dot.color.r=.95;dot.color.g=.95;dot.color.b=.95
            label_marker=copy.deepcopy(dot);label_marker.ns='path_labels';label_marker.type=Marker.TEXT_VIEW_FACING
            label_marker.text=name;label_marker.pose.position.z-=.08;label_marker.scale.z=.035
            label_marker.pose.position.y+=(-.20 if name=='Start' else .20)
            leader=copy.deepcopy(dot);leader.ns='path_label_leaders';leader.type=Marker.LINE_LIST
            leader.pose.position=Point();leader.scale.x=.002
            leader.points=[copy.deepcopy(point),copy.deepcopy(label_marker.pose.position)]
            markers.extend([dot,label_marker,leader])
        setup = json.loads(latest_path(self.out/'setup.json').read_text())
        request = json.loads(latest_path(self.out/(label+'_request.json')).read_text())['motion_plan_request']
        last_time = plan.trajectory.joint_trajectory.points[-1].time_from_start
        duration = last_time.sec + last_time.nanosec * 1e-9
        heading = copy.deepcopy(label_marker)
        heading.ns = 'path_condition';heading.id = 0
        heading.pose.position = Point(x=.35, y=-.15, z=1.03)
        heading.scale.z = .027
        obstacle = 'absent' if label == 'baseline' else f"side {setup['box_size'][0]:.2f} m"
        center = ', '.join(f'{value:.2f}' for value in setup['box_center'])
        heading.text = (f'{label.upper()} | preview only\n'
                        f'Extra obstacle: {obstacle}; center XYZ [{center}] m\n'
                        f"Velocity scale {request['max_velocity_scaling_factor']:.2f}; trajectory {duration:.2f} s")
        markers.append(heading)
        display = DisplayTrajectory();display.model_id = 'panda'
        display.trajectory_start = plan.trajectory_start;display.trajectory = [plan.trajectory]
        self.display.publish(display)
        end = time.monotonic()+self.args.hold
        while time.monotonic() < end:
            self.markers.publish(MarkerArray(markers=markers));self.spin_for(.2)
        print(f'{label}: {len(line.points)} trajectory points; real FK hand path shown in RViz.', flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=['scene','prepare','baseline','obstacle','compare','show','restore'])
    p.add_argument('--output', default='data/planning_scene/practice01')
    p.add_argument('--label', choices=['baseline','obstacle'], default='obstacle')
    p.add_argument('--obstacle-size',type=float,default=.10,help='prepare stage: collision box side in meters')
    p.add_argument('--obstacle-offset',type=float,nargs=3,default=[0,0,0])
    p.add_argument('--speed-scale',type=float,default=.18)
    p.add_argument('--hold', type=float, default=8.)
    args, other = p.parse_known_args();args.official=False;args.home_only=False
    if not np.isfinite(args.obstacle_offset).all() or max(abs(v) for v in args.obstacle_offset)>.5:p.error('obstacle-offset: finite values -0.5..0.5 m')
    if not .02<=args.speed_scale<=.3:p.error('speed-scale: 0.02..0.3')
    if not .03<=args.obstacle_size<=.8:p.error('obstacle-size must be .03..0.8 m')
    rclpy.init(args=other);node=SceneDemo(args)
    try:
        node.spin_for(2)
        if args.stage=='scene':node.workcell_scene()
        elif args.stage=='prepare':node.prepare()
        elif args.stage=='show':
            setup=node.load_setup();node.set_obstacle(setup,args.label=='obstacle');node.show(args.label)
        elif args.stage=='restore':
            node.box('planning_demo_obstacle',[0.,0.,0.],[1.,1.,1.],remove=True)
            node.markers.publish(MarkerArray(markers=[Marker(action=Marker.DELETEALL)]))
            node.execute(node.plan(HOME[:7],'restore'),'restore')
        else:node.compare(args.stage)
    finally:
        node.destroy_node();rclpy.try_shutdown()

if __name__=='__main__':main()
