"""Official Panda MoveIt config adapted to the common cell and native feedback."""
from pathlib import Path
import xml.etree.ElementTree as ET
import os
from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_prefix
from moveit_configs_utils import MoveItConfigsBuilder

ROOT=Path(__file__).resolve().parents[1]

def generate_launch_description():
    cfg=(MoveItConfigsBuilder('moveit_resources_panda')
         .robot_description(file_path='config/panda.urdf.xacro',mappings={'ros2_control_hardware_type':'isaac'})
         .robot_description_semantic(file_path='config/panda.srdf')
         .trajectory_execution(file_path='config/gripper_moveit_controllers.yaml')
         .planning_pipelines(pipelines=['ompl','pilz_industrial_motion_planner']).to_moveit_configs())
    urdf=cfg.robot_description['robot_description']
    if 'topic_based_ros2_control/TopicBasedSystem' not in urdf:
        raise RuntimeError('Expected real topic hardware interface, not mock hardware')
    urdf=urdf.replace('>isaac_joint_commands<','>/joint_command<').replace('>isaac_joint_states<','>/joint_states<')
    # The upstream mimic hand hardware emits 2 names but 1 position with this
    # ros2_control release, even without a hand controller. MoveIt executes arm
    # trajectories; pick_lift_demo opens/closes the hand on /gripper_command.
    # Retain visual/TF joints and remove the unused hand hardware writer.
    tree=ET.fromstring(urdf)
    for hardware in list(tree.findall('ros2_control')):
        joint_names=[joint.attrib['name'] for joint in hardware.findall('joint')]
        if joint_names and all(name.startswith('panda_finger_joint') for name in joint_names):
            tree.remove(hardware)
    urdf=ET.tostring(tree,encoding='unicode')
    # Exact camera mounting transform shared with the authored USD.
    camera_pitch = '-0.6108652382' if os.environ.get('L11_PICK_LIFT') == '1' and os.environ.get('L11_VISION_PICK') != '1' else '0'
    urdf=urdf.replace('</robot>',f'''<link name="wrist_camera_optical_frame"/>
      <joint name="wrist_camera_mount" type="fixed">
        <parent link="panda_hand"/><child link="wrist_camera_optical_frame"/>
        <origin xyz="0.055 0 0.04" rpy="0 {camera_pitch} 0"/>
      </joint></robot>''')
    # ROS optical coordinates +Z forward, +Y down match this camera after the
    # USD -Z/+Y convention is converted by the extra local Rx(pi) rotation.
    cfg.robot_description['robot_description']=urdf
    moveit=cfg.to_dict()
    moveit['moveit_simple_controller_manager']['controller_names']=['panda_arm_controller']
    params={'use_sim_time':True}
    rviz=str(ROOT/('config/ros2/pick_lift.rviz' if os.environ.get('L11_PICK_LIFT') == '1' else 'config/ros2/workcell.rviz'))
    if not Path(rviz).exists():
        raise RuntimeError('Run: bash scripts/containers.sh ros python3 scripts/prepare_rviz.py')
    # MoveGroup destroys its capability loader before the executor. The Pilz
    # sequence plugin must remain mapped until the executor releases its weak
    # callback references; otherwise its control-block vtable can be unmapped.
    # Preload only this node's existing library (no signal/exit-code handling).
    sequence_library = (Path(get_package_prefix('pilz_industrial_motion_planner'))
                        / 'lib' / 'libsequence_capability.so')
    if not sequence_library.is_file():
        raise RuntimeError(f'Missing MoveIt sequence library: {sequence_library}')
    move_group_env = {'LD_PRELOAD': ':'.join(filter(None, [
        str(sequence_library), os.environ.get('LD_PRELOAD', '')]))}
    return LaunchDescription([
        Node(package='robot_state_publisher',executable='robot_state_publisher',parameters=[cfg.robot_description,params],output='screen'),
        Node(package='tf2_ros',executable='static_transform_publisher',name='world_to_base',
             arguments=['--x','0','--y','0','--z','0','--frame-id','world','--child-frame-id','panda_link0'],parameters=[params]),
        Node(package='controller_manager',executable='ros2_control_node',
             parameters=[str(ROOT/'config/ros2/controllers.yaml'),params],output='screen'),
        Node(package='controller_manager',executable='spawner',arguments=['panda_arm_controller','--controller-manager-timeout','90'],output='screen'),
        Node(package='moveit_ros_move_group',executable='move_group',parameters=[moveit,params],
             additional_env=move_group_env,output='screen'),
        Node(package='rviz2',executable='rviz2',arguments=['-d',rviz],parameters=[cfg.robot_description,
             cfg.robot_description_semantic,cfg.robot_description_kinematics,cfg.planning_pipelines,cfg.joint_limits,params],output='screen')])
