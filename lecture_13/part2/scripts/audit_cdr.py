"""Run in ROS2 Humble: deserialize archived CDR and compare every Imu field."""
import base64,json
from pathlib import Path
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.convert import message_to_ordereddict
from sensor_msgs.msg import Imu
root=Path(__file__).resolve().parents[1];counts={}
for case in ['stationary','yaw','roll']:
    count=0
    for line in (root/'results'/case/'ros_imu.jsonl').open():
        row=json.loads(line);msg=deserialize_message(base64.b64decode(row['cdr_base64']),Imu)
        assert message_to_ordereddict(msg)==row['message'],(case,count)
        count+=1
    counts[case]=count
report={'passed':True,'deserialized_messages':counts,'total':sum(counts.values()),'comparison':'Every field in independently deserialized ROS2 CDR equals archived JSON'}
(root/'results/cdr_audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
