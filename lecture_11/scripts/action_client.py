"""Observe feedback, optionally cancel, then print the terminal action status."""
import argparse,time
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from example_interfaces.action import Fibonacci

def main():
    p=argparse.ArgumentParser();p.add_argument('--order',type=int,default=15);p.add_argument('--cancel-after',type=float,default=0);a=p.parse_args()
    rclpy.init();node=Node('practice_action_client');client=ActionClient(node,Fibonacci,'/practice/count')
    try:
        if not client.wait_for_server(timeout_sec=10):raise RuntimeError('Start basics.sh run first')
        future=client.send_goal_async(Fibonacci.Goal(order=a.order),feedback_callback=lambda m:print('FEEDBACK',m.feedback.sequence,flush=True))
        rclpy.spin_until_future_complete(node,future,timeout_sec=10)
        if not future.done():raise TimeoutError('Goal request timed out')
        goal=future.result()
        if not goal.accepted:raise RuntimeError('Goal rejected: order 2..20, one goal at a time')
        result=goal.get_result_async();start=time.monotonic();cancel=None
        while not result.done() and time.monotonic()-start<20:
            rclpy.spin_once(node,timeout_sec=.05)
            if a.cancel_after>0 and cancel is None and time.monotonic()-start>=a.cancel_after:
                cancel=goal.cancel_goal_async()
        if not result.done():raise TimeoutError('No action result')
        print('STATUS',result.result().status,'SEQUENCE',result.result().result.sequence)
    finally:node.destroy_node();rclpy.try_shutdown()
if __name__=='__main__':main()
