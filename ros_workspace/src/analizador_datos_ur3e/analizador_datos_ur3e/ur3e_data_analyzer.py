"""
ROS 2 subscriber node for kinematic data extraction of the UR3e robot.
"""
import rclpy
from dataclasses import dataclass
from rclpy.node import Node
from sensor_msgs.msg import JointState


@dataclass
class JointKinematics:
    """
    Kinematic state of a single robot joint at a given instant.
    """
    position: float = 0.0
    velocity: float = 0.0
    acceleration: float = 0.0


# Ordered 6-DOF arm joints from base to wrist as defined in ur_description and ur3e_rg2.srdf.
# Used to filter out the RG2 gripper joint and enforce a consistent kinematic order.
JOINT_NAMES: list[str] = [
    "shoulder_pan_joint",
    "shoulder_lift_joint",
    "elbow_joint",
    "wrist_1_joint",
    "wrist_2_joint",
    "wrist_3_joint"
]
# Standard topic published by ros2_control's joint_state_broadcaster (sensor_msgs/msg/JointState).
JOINT_STATES_TOPIC: str = "/joint_states"
# Default ROS 2 KEEP_LAST history queue size to buffer incoming samples without high latency.
QOS_DEPTH: int = 10


class UR3EDataAnalyzer(Node):
    """
    Subscriber node that reads real-time joint states from the UR3e manipulator.
    """
    def __init__(self, robot_id: str = "") -> None:
        """
        Initialize the node and subscribe to the joint states topic.

        Args:
            robot_id: Optional prefix ("203", "204", etc.) for multi-robot scenes.
        """
        super().__init__("ur3e_data_analyzer")
        self.joint_names: list[str] = [f"{robot_id}_{j}" for j in JOINT_NAMES] if robot_id else list(JOINT_NAMES)
        self._joint_kinematics: dict[str, JointKinematics] = {joint: JointKinematics() for joint in self.joint_names}
        self._prev_timestamp: float | None = None

        self.create_subscription(JointState, JOINT_STATES_TOPIC, self._callback, QOS_DEPTH)

    def _callback(self, msg: JointState) -> None:
        """
        Process incoming JointState messages and update joint positions.

        Args:
            msg: Incoming JointState message containing joint positions and optional velocities.
        """
        # Ignore messages that do not contain the UR3e arm joints (e.g., RG2 gripper messages)
        if not all(joint in msg.name for joint in self.joint_names):
            return
        timestamp: float = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if not self._update_kinematics(msg, timestamp):
            return
        print(f"[{timestamp:.3f}s] {self._joint_kinematics}")

    def _update_kinematics(self, msg: JointState, timestamp: float) -> bool:
        """
        Update position, velocity, and acceleration for each joint.

        Args:
            msg: Incoming JointState message containing joint positions and optional velocities.
            timestamp: Time in seconds when the message was received.

        Returns:
            True if derivatives were updated, False if initializing or invalid dt.
        """
        dt: float = (timestamp - self._prev_timestamp) if self._prev_timestamp is not None else 0.0
        # Prevent division by zero or negative time intervals (e.g., due to clock resets).
        if self._prev_timestamp is not None and dt <= 0.0:
            return False
        raw_pos: dict[str, float] = dict(zip(msg.name, msg.position))
        raw_vel: dict[str, float] = dict(zip(msg.name, msg.velocity))
        for joint in self.joint_names:
            prev: JointKinematics = self._joint_kinematics[joint]
            pos: float = raw_pos[joint]
            vel: float = raw_vel.get(joint, (pos - prev.position) / dt if dt else 0.0)
            acc: float = (vel - prev.velocity) / dt if dt else 0.0
            self._joint_kinematics[joint] = JointKinematics(pos, vel, acc)
        is_ready: bool = self._prev_timestamp is not None
        self._prev_timestamp = timestamp
        return is_ready


def main(args: list[str] | None = None) -> None:
    """
    Initialize rclpy, spin the UR3EDataAnalyzer node, and handle clean shutdown.
    """
    rclpy.init(args=args)
    node: UR3EDataAnalyzer = UR3EDataAnalyzer()

    print("Connection established, press Ctrl+C to exit")

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        print("\nShutting down data analyzer node...")
        
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()

