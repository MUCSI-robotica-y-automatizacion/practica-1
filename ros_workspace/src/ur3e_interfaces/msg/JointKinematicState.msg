# Custom ROS 2 message for UR3e real-time kinematic data extraction.
# Packages timestamp, trajectory type, and 6-DOF joint positions, velocities, and accelerations.

float64 timestamp
string trajectory_type
string[] joint_names
float64[] positions
float64[] velocities
float64[] accelerations
