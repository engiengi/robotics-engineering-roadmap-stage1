"""Stationary TF from measured USD transforms, never guessed from URDF height."""
import json
from pathlib import Path
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import TransformStamped
from tf2_ros.static_transform_broadcaster import StaticTransformBroadcaster
ROOT=Path(__file__).resolve().parents[1]
rclpy.init();node=Node('lecture13_stationary_tf')
data=json.loads((ROOT/'scene/scene_metadata.json').read_text())
transforms=[]
for parent,child,xyz in [('world','base_link',data['base_link_world_m']),('base_link','base_scan',data['base_link_to_sensor_m'])]:
    # A static transform is valid at every simulation time; keep its stamp zero.
    t=TransformStamped();t.header.frame_id=parent;t.child_frame_id=child
    t.transform.translation.x,t.transform.translation.y,t.transform.translation.z=xyz
    t.transform.rotation.w=1.;transforms.append(t)
publisher=StaticTransformBroadcaster(node);publisher.sendTransform(transforms)
print('Static TF from scene_metadata.json:',[(t.header.frame_id,t.child_frame_id) for t in transforms],flush=True)
try:rclpy.spin(node)
except KeyboardInterrupt:pass
finally:node.destroy_node();rclpy.shutdown()
