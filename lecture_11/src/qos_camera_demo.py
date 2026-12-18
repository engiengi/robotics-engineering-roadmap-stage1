"""Change a camera publisher's offer and a subscriber's request independently."""
import argparse
import json
import time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import Image
from cv_bridge import CvBridge

WINDOW = 'ROS 2 | Publisher -> Subscriber'


def policy_name(reliable):
    return 'RELIABLE' if reliable else 'BEST EFFORT'


def profile(reliable):
    return QoSProfile(depth=5, reliability=(ReliabilityPolicy.RELIABLE if reliable
                                          else ReliabilityPolicy.BEST_EFFORT))


class Demo(Node):
    def __init__(self, status_file=None):
        super().__init__('lecture11_qos_comparison')
        self.bridge = CvBridge()
        self.pub_reliable = self.sub_reliable = False
        self.relay = self.receiver = None
        self.source_frame = self.received_frame = None
        self.source = self.sent = self.received = self.generation = 0
        self.history = []
        self.running = True
        self.pending_key = None
        self.status_file = Path(status_file) if status_file else None
        self.last_status = 0
        self.reconfigure()
        self.create_subscription(Image, '/wrist_camera/image_raw', self.forward,
                                 qos_profile_sensor_data)
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW, 1280, 760)
        cv2.setMouseCallback(WINDOW, self.mouse)
        self.create_timer(.1, self.show)

    def snapshot(self):
        return {'publisher': policy_name(self.pub_reliable),
                'subscriber': policy_name(self.sub_reliable),
                'reliability_compatible': self.pub_reliable or not self.sub_reliable,
                'matched_subscriptions': self.relay.get_subscription_count(),
                'published': self.sent, 'received': self.received,
                'elapsed_seconds': round(time.monotonic() - self.case_start, 2)}

    def report(self):
        return {'source_messages': self.source,
                'cases': self.history + [self.snapshot()]}

    def reconfigure(self):
        # Recreate both endpoints so each trial starts with empty queues/counters.
        if self.receiver is not None:
            self.destroy_subscription(self.receiver)
            self.destroy_publisher(self.relay)
        self.generation += 1
        generation = self.generation
        self.sent = self.received = 0
        self.received_frame = None
        self.case_start = time.monotonic()
        self.relay = self.create_publisher(Image, '/qos_demo/image', profile(self.pub_reliable))
        self.receiver = self.create_subscription(
            Image, '/qos_demo/image', lambda msg: self.receive(msg, generation),
            profile(self.sub_reliable))

    def change(self, key):
        self.history.append(self.snapshot())
        if key == 'p':
            self.pub_reliable = not self.pub_reliable
        elif key == 's':
            self.sub_reliable = not self.sub_reliable
        elif key == '0':
            self.pub_reliable = self.sub_reliable = False
        self.reconfigure()

    def forward(self, msg):
        self.source += 1
        self.source_frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        self.relay.publish(msg)
        self.sent += 1

    def receive(self, msg, generation):
        if generation != self.generation:
            return
        self.received += 1
        self.received_frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')

    def mouse(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and 45 <= y <= 90:
            if 20 <= x <= 610:
                self.pending_key = 'p'
            elif 670 <= x <= 1260:
                self.pending_key = 's'

    def show(self):
        panel = np.full((760, 1280, 3), 28, np.uint8)

        def text(value, x, y, size=.65, color=(235, 235, 235)):
            cv2.putText(panel, value, (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                        size, color, 1, cv2.LINE_AA)

        text('PUBLISHER: sends camera images', 20, 30, .8)
        text('SUBSCRIBER: receives camera images', 670, 30, .8)
        for x, key, name in [(20, 'P', policy_name(self.pub_reliable)),
                              (670, 'S', policy_name(self.sub_reliable))]:
            cv2.rectangle(panel, (x, 45), (x + 590, 90), (100, 80, 45), -1)
            text(f'[{key}] {name}   (click to change)', x + 12, 75, .75)
        text(f'Offer | Published: {self.sent}', 20, 120)
        text(f'Request | Received: {self.received}', 670, 120)
        matched = self.relay.get_subscription_count()
        compatible = self.pub_reliable or not self.sub_reliable
        if not compatible:
            state = 'INCOMPATIBLE: BEST EFFORT offer cannot meet RELIABLE request'
            color = (100, 160, 255)
        elif matched:
            state = 'MATCHED: publisher offer meets subscriber request'
            color = (130, 230, 140)
        else:
            state = 'COMPATIBLE: waiting for endpoint discovery...'
            color = (180, 210, 240)
        text(state, 20, 158, .7, color)
        cv2.arrowedLine(panel, (470, 180), (810, 180), color, 2, tipLength=.06)
        text('/qos_demo/image', 525, 207, .6)
        for x, frame in [(20, self.source_frame), (670, self.received_frame)]:
            if frame is not None:
                scale = min(590 / frame.shape[1], 360 / frame.shape[0])
                width, height = round(frame.shape[1] * scale), round(frame.shape[0] * scale)
                left, top = x + (590 - width) // 2, 220 + (360 - height) // 2
                panel[top:top + height, left:left + width] = cv2.resize(frame, (width, height))
        if self.source_frame is None:
            text('Waiting for Isaac Sim camera...', 40, 400)
        if self.received_frame is None:
            text('No received image' if not compatible else 'Waiting for image...', 700, 400)
        text('Camera image supplied to publisher', 20, 609, .6)
        text('Image delivered to subscriber', 670, 609, .6)
        text('BEST EFFORT: delivery without retries.  RELIABLE: retries for reliable delivery.', 20, 647, .63)
        text('Subscriber requests a minimum; publisher must offer at least that reliability.', 20, 680, .63)
        text('P: publisher | S: subscriber | 0: reset | Q: save & finish', 20, 724, .75, (100, 190, 255))
        cv2.imshow(WINDOW, panel)
        raw_key = cv2.waitKey(1) & 255
        key = self.pending_key or (chr(raw_key).lower() if raw_key < 128 else '')
        self.pending_key = None
        if key == 'q' or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            self.running = False
        elif key in ('p', 's', '0'):
            self.change(key)
        if self.status_file and time.monotonic() - self.last_status >= 1:
            self.status_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.status_file.with_suffix('.tmp')
            temporary.write_text(json.dumps(self.report(), indent=2))
            temporary.replace(self.status_file)
            self.last_status = time.monotonic()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=float, default=0)
    parser.add_argument('--output', default='data/qos_comparison.json')
    parser.add_argument('--status-file', help='Optional live observation JSON file')
    args, other = parser.parse_known_args()
    rclpy.init(args=other)
    node = Demo(args.status_file)
    start = time.monotonic()
    try:
        while rclpy.ok() and node.running and (not args.duration or time.monotonic() - start < args.duration):
            rclpy.spin_once(node, timeout_sec=.1)
    except KeyboardInterrupt:
        pass
    finally:
        report = node.report()
        out = new_file(args.output)
        out.write_text(json.dumps(report, indent=2))
        print(json.dumps(report), flush=True)
        node.destroy_node()
        rclpy.try_shutdown()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
