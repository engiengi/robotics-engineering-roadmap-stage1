"""Reuse lecture 11 Panda model/TF, without a competing trajectory controller."""
from pathlib import Path
from launch import LaunchDescription
from launch_ros.actions import Node
from moveit_configs_utils import MoveItConfigsBuilder
ROOT=Path(__file__).resolve().parents[1]

def generate_launch_description():
    c=MoveItConfigsBuilder('moveit_resources_panda').robot_description(file_path='config/panda.urdf.xacro').to_moveit_configs()
    urdf=c.robot_description['robot_description'].replace('</robot>','''<link name="wrist_camera_optical_frame"/><joint name="wrist_camera_mount" type="fixed"><parent link="panda_hand"/><child link="wrist_camera_optical_frame"/><origin xyz="0.055 0 0.04" rpy="0 0 0"/></joint></robot>''')
    return LaunchDescription([
        Node(package='robot_state_publisher',executable='robot_state_publisher',parameters=[{'robot_description':urdf,'use_sim_time':True}],output='screen'),
        Node(package='tf2_ros',executable='static_transform_publisher',name='world_to_base',arguments=['--frame-id','world','--child-frame-id','panda_link0'],parameters=[{'use_sim_time':True}])])
