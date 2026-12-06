"""
Send zero velocity when /cmd_vel goes quiet.

The car keeps driving on its last command forever (status.md, 2026-12-07), so a crashed
teleop or planner would leave it moving. This node publishes zero on the same topic.
"""
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


def is_zero(msg):
    v, w = msg.linear, msg.angular
    return not any((v.x, v.y, v.z, w.x, w.y, w.z))


class Watchdog:
    """Decides when to send zero; kept free of ROS so it can be tested alone."""

    ZERO_REPEATS = 3  # a single message can be lost over Wi-Fi

    def __init__(self, timeout):
        self.timeout = timeout
        self.last_motion = None
        self.zeros_left = 0

    def on_command(self, now, zero):
        if zero:  # includes our own zeros coming back; pending repeats still go out
            self.last_motion = None
        else:
            self.last_motion = now

    def should_send_zero(self, now):
        if self.last_motion is not None and now - self.last_motion > self.timeout:
            self.last_motion = None
            self.zeros_left = self.ZERO_REPEATS
        if self.zeros_left > 0:
            self.zeros_left -= 1
            return True
        return False


class CmdVelTimeout(Node):

    def __init__(self):
        super().__init__('cmd_vel_timeout')
        timeout = self.declare_parameter('timeout', 0.5).value
        self.watchdog = Watchdog(timeout)
        self.pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.create_subscription(Twist, 'cmd_vel', self.on_cmd, 10)
        self.create_timer(0.05, self.check)
        self.get_logger().info(f'zero velocity after {timeout:.2f} s without a command')

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def on_cmd(self, msg):
        self.watchdog.on_command(self.now(), is_zero(msg))

    def check(self):
        if self.watchdog.should_send_zero(self.now()):
            self.pub.publish(Twist())
            self.get_logger().warn('no command for %.2f s: sent zero' % self.watchdog.timeout,
                                   throttle_duration_sec=2.0)


def main():
    rclpy.init()
    node = CmdVelTimeout()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
