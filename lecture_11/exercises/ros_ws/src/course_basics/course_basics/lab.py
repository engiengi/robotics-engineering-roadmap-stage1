"""A ROS-only learning node. No robot controller topics are used."""
import math,time,threading
import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer,CancelResponse,GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rcl_interfaces.msg import SetParametersResult
from std_msgs.msg import Float64
from std_srvs.srv import Trigger
from example_interfaces.action import Fibonacci

class Lab(Node):
    def __init__(self):
        super().__init__('course_basics');self.value=0.;self.active=False;self.lock=threading.Lock()
        self.declare_parameter('gain',1.);self.add_on_set_parameters_callback(self.parameters)
        self.pub=self.create_publisher(Float64,'/practice/output',10)
        self.create_subscription(Float64,'/practice/input',self.receive,10)
        self.create_timer(.2,self.publish)
        self.create_service(Trigger,'/practice/reset',self.reset)
        self.action=ActionServer(self,Fibonacci,'/practice/count',execute_callback=self.execute,
            goal_callback=self.goal,cancel_callback=lambda _:CancelResponse.ACCEPT,callback_group=ReentrantCallbackGroup())
    def parameters(self,params):
        for p in params:
            if p.name=='gain' and (p.type_!=rclpy.Parameter.Type.DOUBLE or not math.isfinite(p.value) or not 0<=p.value<=10):
                return SetParametersResult(successful=False,reason='gain: floating point 0.0..10.0')
        return SetParametersResult(successful=True)
    def receive(self,msg):
        if math.isfinite(msg.data):self.value=msg.data
    def publish(self):self.pub.publish(Float64(data=self.value*self.get_parameter('gain').value))
    def reset(self,request,response):
        self.value=0.;response.success=True;response.message='input reset to 0';return response
    def goal(self,request):
        with self.lock:
            if self.active or not 2<=request.order<=20:return GoalResponse.REJECT
            self.active=True;return GoalResponse.ACCEPT
    def execute(self,handle):
        seq=[0,1]
        try:
            while len(seq)<handle.request.order:
                if handle.is_cancel_requested:
                    handle.canceled();return Fibonacci.Result(sequence=seq)
                if not rclpy.ok():handle.abort();return Fibonacci.Result(sequence=seq)
                seq.append(seq[-1]+seq[-2]);handle.publish_feedback(Fibonacci.Feedback(sequence=seq));time.sleep(.4)
            handle.succeed();return Fibonacci.Result(sequence=seq)
        finally:
            with self.lock:self.active=False

def main():
    rclpy.init();node=Lab();executor=MultiThreadedExecutor(num_threads=3);executor.add_node(node)
    try:executor.spin()
    except KeyboardInterrupt:pass
    finally:executor.shutdown();node.destroy_node();rclpy.try_shutdown()
