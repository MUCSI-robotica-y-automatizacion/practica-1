"""
ROS 2 subscriber node for kinematic data extraction of the UR3e robot.
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState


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
        self._joint_positions: dict[str, float] = {}
        self.create_subscription(JointState, JOINT_STATES_TOPIC, self._callback, QOS_DEPTH)

    def _callback(self, msg: JointState) -> None:
        """
        Process incoming JointState messages and update joint positions.
        """
        # Ignore messages that do not contain the UR3e arm joints (e.g., RG2 gripper messages)
        if not all(joint in msg.name for joint in self.joint_names):
            return
        raw_positions: dict[str, float] = dict(zip(msg.name, msg.position))
        for joint in self.joint_names:
            self._joint_positions[joint] = raw_positions[joint]
        print(f"Received joint positions: {self._joint_positions}")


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

