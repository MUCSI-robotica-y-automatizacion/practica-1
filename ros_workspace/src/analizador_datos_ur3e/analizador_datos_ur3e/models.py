"""
Data models for UR3e joint kinematics and trajectory recording.
"""
from dataclasses import dataclass, field


@dataclass
class JointKinematics:
    """
    Kinematic state of a single robot joint at a given instant.
    """
    position: float = 0.0
    velocity: float = 0.0
    acceleration: float = 0.0


@dataclass
class TrajectorySample:
    """
    Time-stamped kinematic snapshot of all robot joints at a given instant.
    """
    timestamp: float
    joints: dict[str, JointKinematics]


@dataclass
class TrajectoryRecord:
    """
    Complete record of a single executed trajectory with its ID, type, and samples.
    """
    trajectory_id: int
    trajectory_type: str
    samples: list[TrajectorySample] = field(default_factory=list)
