"""
CSV export utilities for recorded UR3e kinematic trajectories.
"""
import csv
from pathlib import Path

from analizador_datos_ur3e.models import TrajectoryRecord

# Directory where trajectory CSV files will be exported
# (ros_workspace/src/analizador_datos_ur3e/data).
OUTPUT_DIR: Path = Path(__file__).resolve().parent.parent / "data"


def save_trajectories_to_csv(
    trajectories: dict[int, TrajectoryRecord],
    joint_names: list[str],
    output_dir: Path = OUTPUT_DIR,
) -> None:
    """
    Export all recorded trajectories to individual CSV files in wide format.

    Args:
        trajectories: Dictionary mapping trajectory IDs to their TrajectoryRecord.
        joint_names: Ordered list of joint names to determine column order.
        output_dir: Target directory for the generated CSV files.
    """
    if not trajectories:
        print("No trajectories were recorded.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    header: list[str] = ["timestamp"] + [
        f"{joint}_{metric}"
        for joint in joint_names
        for metric in ("pos", "vel", "acc")
    ]

    for record in trajectories.values():
        if not record.samples:
            continue
        filename: str = f"trajectory_{record.trajectory_id}_{record.trajectory_type}.csv"
        file_path: Path = output_dir / filename
        with file_path.open(mode="w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(header)
            for sample in record.samples:
                row: list[float] = [sample.timestamp] + [
                    value
                    for joint in joint_names
                    for value in (
                        sample.joints[joint].position,
                        sample.joints[joint].velocity,
                        sample.joints[joint].acceleration,
                    )
                ]
                writer.writerow(row)
        print(f"Saved {len(record.samples)} samples to {file_path}")
