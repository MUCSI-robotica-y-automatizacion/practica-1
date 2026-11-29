"""
ROS 2 subscriber node for kinematic data extraction of the UR3e robot.
"""
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from ur3e_interfaces.msg import JointKinematicState

from analizador_datos_ur3e.models import (
    JointKinematics,
    TrajectoryRecord,
    TrajectorySample,
)
from analizador_datos_ur3e.trajectory_storage import save_trajectories_to_csv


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
# Minimum angular speed (rad/s) required to consider a joint in motion.
VELOCITY_THRESHOLD: float = 1e-3
# Topic used to receive the active trajectory type ("joint", "linear", "circular").
TRAJECTORY_TYPE_TOPIC: str = "/trajectory_type"
# Topic used to publish real-time custom kinematic state messages
# (ur3e_interfaces/msg/JointKinematicState).
JOINT_KINEMATICS_TOPIC: str = "/joint_kinematics"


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
        self.joint_names: list[str] = (
            [f"{robot_id}_{j}" for j in JOINT_NAMES] if robot_id else list(JOINT_NAMES)
        )
        self._joint_kinematics: dict[str, JointKinematics] = {
            joint: JointKinematics() for joint in self.joint_names
        }
        self._trajectories: dict[int, TrajectoryRecord] = {}
        self._trajectory_id: int = 0
        self._prev_timestamp: float | None = None

        self.create_subscription(JointState, JOINT_STATES_TOPIC, self._callback, QOS_DEPTH)
        self.create_subscription(String, TRAJECTORY_TYPE_TOPIC, self._type_callback, QOS_DEPTH)
        self._kinematics_pub = self.create_publisher(
            JointKinematicState, JOINT_KINEMATICS_TOPIC, QOS_DEPTH
        )

    def _callback(self, msg: JointState) -> None:
        """
        Process incoming JointState messages, update kinematics, and record motion samples.

        Args:
            msg: Incoming JointState message containing joint positions and optional velocities.
        """
        # Ignore messages that do not contain the UR3e arm joints (e.g., RG2 gripper messages)
        if not all(joint in msg.name for joint in self.joint_names):
            return
        timestamp: float = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if not self._update_kinematics(msg, timestamp):
            return
        # Smart data ingestion: ignore static periods when the robot is not moving
        if not self._is_moving():
            return
        self._record_sample(timestamp)
        self._publish_kinematics(timestamp)

    def _type_callback(self, msg: String) -> None:
        """
        Initialize a new trajectory record when a trajectory type message is received.

        Args:
            msg: Incoming String message containing the trajectory type
                ("joint", "linear", "circular").
        """
        trajectory_type: str = msg.data
        self._trajectory_id += 1
        self._trajectories[self._trajectory_id] = TrajectoryRecord(
            trajectory_id=self._trajectory_id,
            trajectory_type=trajectory_type,
            samples=[]
        )
        self.get_logger().info(
            f"Started trajectory #{self._trajectory_id} (type: {trajectory_type})"
        )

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

    def _is_moving(self) -> bool:
        """
        Check whether any joint velocity exceeds the motion threshold.

        Returns:
            True if at least one joint is moving, False if the robot is static.
        """
        return any(
            abs(kinematics.velocity) > VELOCITY_THRESHOLD
            for kinematics in self._joint_kinematics.values()
        )

    def _record_sample(self, timestamp: float) -> None:
        """
        Append the current kinematic snapshot to the active trajectory record.

        Args:
            timestamp: Time in seconds when the sample was recorded.
        """
        # Fallback if the robot is moved externally (e.g., from RViz)
        # without publishing to /trajectory_type
        if not self._trajectories:
            self._type_callback(String(data="unknown"))
        self._trajectories[self._trajectory_id].samples.append(
            TrajectorySample(timestamp=timestamp, joints=dict(self._joint_kinematics))
        )

    def _publish_kinematics(self, timestamp: float) -> None:
        """
        Publish joint positions, velocities, and accelerations in one custom message.

        Args:
            timestamp: Time in seconds corresponding to the kinematic snapshot.
        """
        msg = JointKinematicState()
        msg.timestamp = timestamp
        msg.trajectory_type = self._trajectories[self._trajectory_id].trajectory_type
        msg.joint_names = list(self.joint_names)
        msg.positions = [self._joint_kinematics[joint].position for joint in self.joint_names]
        msg.velocities = [self._joint_kinematics[joint].velocity for joint in self.joint_names]
        msg.accelerations = [
            self._joint_kinematics[joint].acceleration for joint in self.joint_names
        ]
        self._kinematics_pub.publish(msg)

    def export_data(self) -> None:
        """
        Export all recorded trajectories to CSV files.
        """
        save_trajectories_to_csv(self._trajectories, self.joint_names)


def main(args: list[str] | None = None) -> None:
    """
    Initialize rclpy, spin the UR3EDataAnalyzer node, and handle clean shutdown.
    """
    rclpy.init(args=args)
    node: UR3EDataAnalyzer = UR3EDataAnalyzer()

    print("Connection established, press Ctrl+C to exit")

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        print("\nShutting down data analyzer node...")
    except Exception:
        # Ctrl+C can shut down the context while spin() builds its wait set (RCLError).
        if rclpy.ok():
            raise
        print("\nShutting down data analyzer node...")
    finally:
        # Export even if Ctrl+C interrupts spin() in any other way.
        node.export_data()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
