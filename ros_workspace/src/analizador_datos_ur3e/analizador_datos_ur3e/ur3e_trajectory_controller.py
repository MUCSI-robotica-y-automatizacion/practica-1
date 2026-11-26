#!/usr/bin/python3

import copy
import threading
import time

from math import pi, cos, sin
from typing import List
from copy import deepcopy #Para copiar objetos complejos sin referencias compartidas

import rclpy
import rclpy.duration
import rclpy.time
from control_msgs.action import GripperCommand
from geometry_msgs.msg import Pose, PoseStamped
from moveit_msgs.action import ExecuteTrajectory, MoveGroup
from moveit_msgs.msg import (
    CollisionObject,
    Constraints,
    JointConstraint,
    MoveItErrorCodes,
    OrientationConstraint,
    PlanningScene,
    PositionConstraint,
    RobotState,
)
from moveit_msgs.srv import ApplyPlanningScene, GetCartesianPath
from rclpy.action import ActionClient
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import JointState
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

SISTEMA_REFERENCIA = "world"  # En ROS 2 el sistema de referencia raíz del robot es "world"
GRUPO = "robot"
EFECTOR_FINAL = "wrist_3_link"
ARTICULACIONES = ["shoulder_pan_joint", "shoulder_lift_joint", "elbow_joint",
                  "wrist_1_joint", "wrist_2_joint", "wrist_3_joint"]
FACTOR_ESCALA = 0.1  # Velocidad y aceleración máximas (fracción de las máximas del robot)


class PosicionRobot(Node):
    def __init__(self, id_robot: str = "") -> None:
        super().__init__("ur3e_trajectory_controller")
        if id_robot:
            self.group_name = f"robot_{id_robot}"
            self.efector_final = f"{id_robot}_{EFECTOR_FINAL}"
            self.articulaciones = [f"{id_robot}_{j}" for j in ARTICULACIONES]
            accion_pinza = f"robot_{id_robot}/rg2_action_server"
        else:
            self.group_name = GRUPO
            self.efector_final = EFECTOR_FINAL
            self.articulaciones = list(ARTICULACIONES)
            accion_pinza = "rg2_action_server"
        self.__estado_articulaciones = {}
        
        self.create_subscription(JointState, "/joint_states", self.__cb_joint_states, 10)
        self.trajectory_type_pub = self.create_publisher(String, "/trajectory_type", 10)

        self.move_group_client = ActionClient(self, MoveGroup, "move_action")
        self.execute_client = ActionClient(self, ExecuteTrajectory, "execute_trajectory")
        self.gripper_action_client = ActionClient(self, GripperCommand, accion_pinza)
        self.cartesian_client = self.create_client(GetCartesianPath, "/compute_cartesian_path")
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)


        # El siguiente código es para que se ejecute continuamente y no solo imprima una vez la salida y se cierre
        self.ejecutor = MultiThreadedExecutor()
        self.ejecutor.add_node(self)
        threading.Thread(target=self.ejecutor.spin, daemon=True).start()

        while not all(j in self.__estado_articulaciones for j in self.articulaciones):
                    time.sleep(0.05)

    @staticmethod
    def __esperar(future):
        while not future.done():
            time.sleep(0.01)
        return future.result()

    def __cb_joint_states(self, msg: JointState) -> None:
        for nombre, posicion in zip(msg.name, msg.position):
            self.__estado_articulaciones[nombre] = posicion

    def articulaciones_actuales(self) -> list:
        return [self.__estado_articulaciones[j] for j in self.articulaciones]

    def __ir_a(self, restricciones: Constraints, wait: bool) -> bool:
        goal = MoveGroup.Goal()
        goal.request.group_name = self.group_name
        goal.request.num_planning_attempts = 10
        goal.request.allowed_planning_time = 5.0
        goal.request.max_velocity_scaling_factor = FACTOR_ESCALA
        goal.request.max_acceleration_scaling_factor = FACTOR_ESCALA
        goal.request.goal_constraints.append(restricciones)
        goal.request.start_state.is_diff = True
        goal.planning_options.planning_scene_diff.is_diff = True
        goal.planning_options.planning_scene_diff.robot_state.is_diff = True
        goal.planning_options.plan_only = False
    
        goal_handle = self.__esperar(self.move_group_client.send_goal_async(goal))
        if not goal_handle.accepted:
            return False
        if not wait:
            return True
        resultado = self.__esperar(goal_handle.get_result_async()).result
        return resultado.error_code.val == MoveItErrorCodes.SUCCESS

    #Joint
    def mover_articulaciones(self, joint_goal: List[float], wait: bool = True) -> bool:
        restricciones = Constraints()
        for nombre, valor in zip(self.articulaciones, joint_goal):
            restricciones.joint_constraints.append(JointConstraint(
                joint_name=nombre, position=float(valor),
                tolerance_above=0.001, tolerance_below=0.001, weight=1.0))
        return self.__ir_a(restricciones, wait)

    def _obtener_pose_actual(self) -> Pose:
        transformacion = self.tf_buffer.lookup_transform(
            SISTEMA_REFERENCIA,
            self.efector_final,
            rclpy.time.Time(),
            timeout=rclpy.duration.Duration(seconds=2.0),
        )
        pose = Pose()
        pose.position.x = transformacion.transform.translation.x
        pose.position.y = transformacion.transform.translation.y
        pose.position.z = transformacion.transform.translation.z
        pose.orientation = transformacion.transform.rotation
        return pose

    #Función para ejecutar una trayectoria cartesiana a partir de una lista de poses
    def _ejecutar_waypoints_cartesianos(self, waypoints: List[Pose]) -> bool:
        """Planifica y ejecuta una trayectoria cartesiana a partir de una lista de poses."""
        if not self.cartesian_client.wait_for_service(timeout_sec=5.0):
            self.get_logger().error("Servicio /compute_cartesian_path no disponible.")
            return False

        peticion = GetCartesianPath.Request()
        peticion.header.frame_id = SISTEMA_REFERENCIA
        peticion.group_name = self.group_name
        peticion.link_name = self.efector_final
        peticion.waypoints = waypoints
        peticion.max_step = 0.005        # Resolución de 5 mm entre puntos
        peticion.jump_threshold = 0.0    # Desactiva detección de saltos bruscos
        peticion.avoid_collisions = True

        respuesta = self.__esperar(self.cartesian_client.call_async(peticion))
        if respuesta.fraction < 0.90:
            self.get_logger().warn(f"Trayectoria incompleta: solo {respuesta.fraction*100:.1f}%")
            return False

        goal = ExecuteTrajectory.Goal()
        goal.trajectory = respuesta.solution
        goal_handle = self.__esperar(self.execute_client.send_goal_async(goal))
        if not goal_handle.accepted:
            return False

        resultado = self.__esperar(goal_handle.get_result_async()).result
        return resultado.error_code.val == MoveItErrorCodes.SUCCESS

    #Movimiento lineal del robot a partir de una lista de poses
    def mover_lineal(self, dx: float, dy: float, dz: float) -> bool:
        """Desplaza el efector final en línea recta según los incrementos (dx, dy, dz)."""
        pose_inicial = self._obtener_pose_actual()
        pose_objetivo = deepcopy(pose_inicial)
        pose_objetivo.position.x += dx
        pose_objetivo.position.y += dy
        pose_objetivo.position.z += dz

        return self._ejecutar_waypoints_cartesianos([pose_objetivo])

    #Movmiento circular del robot a partir de una lista de poses
    def mover_circular(self, radio: float, puntos: int = 36, horario: bool = False) -> bool:
        """Describe una circunferencia completa en el plano XY manteniendo la orientación."""
        pose_inicial = self._obtener_pose_actual()
        # El centro del círculo estará desplazado 'radio' metros en X respecto al punto inicial
        centro_x = pose_inicial.position.x - radio
        centro_y = pose_inicial.position.y

        sentido = -1.0 if horario else 1.0

        waypoints = []
        for i in range(1, puntos + 1):
            angulo = sentido * (2.0 * pi * i) / puntos
            pose_punto = deepcopy(pose_inicial)
            pose_punto.position.x = centro_x + radio * cos(angulo)
            pose_punto.position.y = centro_y + radio * sin(angulo)
            waypoints.append(pose_punto)

        return self._ejecutar_waypoints_cartesianos(waypoints)


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    nodo = PosicionRobot()

    pi_medios = pi / 2

    print("Conexión establecida, Ctrl+C para salir")

    #Mover el robot a la posición inicial
    print("\nMoviendo el robot a la posición inicial:")
    nodo.mover_articulaciones([0, -pi_medios, 0, -pi_medios, 0, 0])

    #Movimiento joint del robot
    print("\nMovimiento joint del robot")
    print("-----Posición inicial:", nodo.articulaciones_actuales())
    nodo.trajectory_type_pub.publish(String(data="joint"))
    #Grados en radianes
    nodo.mover_articulaciones([2.27, -1.12, 1.13, -1.62, -1.55, 0.0]) 
    print("Posición final:", nodo.articulaciones_actuales())

    #Pendiente de implementar el movimiento lineal
    #GetCartesianPath
    print("\nMovimiento lineal del robot")
    print("-----Posición inicial:", nodo.articulaciones_actuales())
    nodo.trajectory_type_pub.publish(String(data="linear"))
    nodo.mover_lineal(0.0, -0.3, 0) #mover el efector final 30 cm en -Y
    nodo.mover_lineal(0.0, 0.35, 0) #mover el efector final 35 cm en Y
    print("Posición final:", nodo.articulaciones_actuales())

    #Movimiento circular del robot 
    print("\nMovimiento circular de la base del robot")
    print("-----Posición inicial:", nodo.articulaciones_actuales())
    nodo.trajectory_type_pub.publish(String(data="circular"))
    nodo.mover_circular(0.1, 36, False) #Mover el efector final en un círculo de radio 10 cm
    nodo.mover_circular(0.05, 36, True) #Mover el efector final en un círculo de radio 5 cm al lado contrario
    print("Posición final:", nodo.articulaciones_actuales())

    nodo.ejecutor.shutdown()
    nodo.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
