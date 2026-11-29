#!/usr/bin/python3
"""Nodo ROS 2 que mueve el UR3e con MoveIt 2 en trayectorias joint, lineal y circular."""

from copy import deepcopy  # Copia profunda: cada waypoint es una Pose independiente
from math import cos, pi, sin
import threading
import time
from typing import Any

from control_msgs.action import GripperCommand
from geometry_msgs.msg import Pose
from moveit_msgs.action import ExecuteTrajectory, MoveGroup
from moveit_msgs.msg import Constraints, JointConstraint, MoveItErrorCodes
from moveit_msgs.srv import GetCartesianPath
import rclpy
from rclpy.action import ActionClient
import rclpy.duration
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.task import Future
import rclpy.time
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

SISTEMA_REFERENCIA = "world"  # En ROS 2 el sistema de referencia raíz del robot es "world"
GRUPO = "robot"
EFECTOR_FINAL = "wrist_3_link"
ARTICULACIONES = ["shoulder_pan_joint", "shoulder_lift_joint", "elbow_joint",
                  "wrist_1_joint", "wrist_2_joint", "wrist_3_joint"]
FACTOR_ESCALA = 0.1  # Velocidad y aceleración máximas (fracción de las máximas del robot)

# Topics: estado articular que publica joint_state_broadcaster y etiqueta de trayectoria
# que lee el analizador para separar los datos de cada movimiento.
TOPIC_ESTADO_ARTICULACIONES = "/joint_states"
TOPIC_TIPO_TRAYECTORIA = "/trajectory_type"
QOS_PROFUNDIDAD = 10  # Cola KEEP_LAST por defecto en ROS 2

# Sondeo de los futures y de la llegada del primer /joint_states.
PERIODO_SONDEO_FUTURE_S = 0.01
PERIODO_SONDEO_ESTADO_S = 0.05

# Planificación con MoveGroup (movimientos joint).
INTENTOS_PLANIFICACION = 10
TIEMPO_PLANIFICACION_S = 5.0
TOLERANCIA_ARTICULAR_RAD = 0.001  # Margen aceptado alrededor de cada ángulo objetivo
PESO_RESTRICCION = 1.0

# Trayectorias cartesianas (movimientos lineal y circular).
ESPERA_SERVICIO_S = 5.0
ESPERA_TF_S = 2.0
PASO_CARTESIANO_M = 0.005  # Resolución de 5 mm entre puntos interpolados
UMBRAL_SALTO = 0.0  # 0.0 desactiva la detección de saltos bruscos en el espacio articular
FRACCION_MINIMA = 0.90  # Porción mínima de la trayectoria que debe poder planificarse

# Secuencia de la práctica (ángulos en radianes, distancias en metros).
POSICION_INICIAL = [0.0, -pi / 2, 0.0, -pi / 2, 0.0, 0.0]
OBJETIVO_JOINT = [2.27, -1.12, 1.13, -1.62, -1.55, 0.0]
DESPLAZAMIENTO_LINEAL_IDA_Y = -0.3
DESPLAZAMIENTO_LINEAL_VUELTA_Y = 0.35
RADIO_CIRCULO_GRANDE = 0.1
RADIO_CIRCULO_PEQUENO = 0.05
PUNTOS_CIRCULO = 36  # Un waypoint cada 10 grados


class PosicionRobot(Node):
    """Cliente de MoveIt 2 que mueve el UR3e y etiqueta cada trayectoria ejecutada."""

    def __init__(self, id_robot: str = "") -> None:
        """Crea los clientes de MoveIt y espera a conocer el estado de todas las articulaciones."""
        super().__init__("posicion_robot")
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
        self._estado_articulaciones: dict[str, float] = {}

        self.create_subscription(
            JointState, TOPIC_ESTADO_ARTICULACIONES, self._cb_joint_states, QOS_PROFUNDIDAD)
        self.trajectory_type_pub = self.create_publisher(
            String, TOPIC_TIPO_TRAYECTORIA, QOS_PROFUNDIDAD)

        self.move_group_client = ActionClient(self, MoveGroup, "move_action")
        self.execute_client = ActionClient(self, ExecuteTrajectory, "execute_trajectory")
        self.gripper_action_client = ActionClient(self, GripperCommand, accion_pinza)
        self.cartesian_client = self.create_client(GetCartesianPath, "/compute_cartesian_path")
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        # El ejecutor gira en un hilo aparte: así los callbacks (joint_states, acciones)
        # se siguen atendiendo mientras main() espera de forma bloqueante cada movimiento.
        self.ejecutor = MultiThreadedExecutor()
        self.ejecutor.add_node(self)
        threading.Thread(target=self.ejecutor.spin, daemon=True).start()

        # Wait for MoveIt, as the class control_robot.py does: a goal sent before the server
        # is discovered is lost, and the node then waits forever.
        self.get_logger().info("Waiting for MoveIt (move_group)...")
        self.move_group_client.wait_for_server()
        self.execute_client.wait_for_server()

        # Sin una posición conocida de cada articulación no se puede planificar nada.
        while not all(j in self._estado_articulaciones for j in self.articulaciones):
            time.sleep(PERIODO_SONDEO_ESTADO_S)

    @staticmethod
    def _esperar(future: Future) -> Any:
        """Bloquea hasta que el future termina y devuelve su resultado."""
        while not future.done():
            time.sleep(PERIODO_SONDEO_FUTURE_S)
        return future.result()

    def _cb_joint_states(self, msg: JointState) -> None:
        """Guarda la última posición recibida de cada articulación."""
        for nombre, posicion in zip(msg.name, msg.position):
            self._estado_articulaciones[nombre] = posicion

    def articulaciones_actuales(self) -> list[float]:
        """Devuelve la posición actual de las seis articulaciones del brazo, en radianes."""
        return [self._estado_articulaciones[j] for j in self.articulaciones]

    def _ir_a(self, restricciones: Constraints, wait: bool) -> bool:
        """Planifica y ejecuta con MoveGroup; si wait, espera y devuelve si tuvo éxito."""
        goal = MoveGroup.Goal()
        goal.request.group_name = self.group_name
        goal.request.num_planning_attempts = INTENTOS_PLANIFICACION
        goal.request.allowed_planning_time = TIEMPO_PLANIFICACION_S
        goal.request.max_velocity_scaling_factor = FACTOR_ESCALA
        goal.request.max_acceleration_scaling_factor = FACTOR_ESCALA
        goal.request.goal_constraints.append(restricciones)
        goal.request.start_state.is_diff = True
        goal.planning_options.planning_scene_diff.is_diff = True
        goal.planning_options.planning_scene_diff.robot_state.is_diff = True
        goal.planning_options.plan_only = False

        goal_handle = self._esperar(self.move_group_client.send_goal_async(goal))
        if not goal_handle.accepted:
            return False
        if not wait:
            return True
        resultado = self._esperar(goal_handle.get_result_async()).result
        return resultado.error_code.val == MoveItErrorCodes.SUCCESS

    def mover_articulaciones(self, joint_goal: list[float], wait: bool = True) -> bool:
        """Movimiento joint: lleva cada articulación al ángulo indicado (radianes)."""
        restricciones = Constraints()
        for nombre, valor in zip(self.articulaciones, joint_goal):
            restricciones.joint_constraints.append(JointConstraint(
                joint_name=nombre, position=float(valor),
                tolerance_above=TOLERANCIA_ARTICULAR_RAD,
                tolerance_below=TOLERANCIA_ARTICULAR_RAD,
                weight=PESO_RESTRICCION))
        return self._ir_a(restricciones, wait)

    def _obtener_pose_actual(self) -> Pose:
        """Lee de TF la pose actual del efector final respecto al sistema de referencia."""
        transformacion = self.tf_buffer.lookup_transform(
            SISTEMA_REFERENCIA,
            self.efector_final,
            rclpy.time.Time(),
            timeout=rclpy.duration.Duration(seconds=ESPERA_TF_S),
        )
        pose = Pose()
        pose.position.x = transformacion.transform.translation.x
        pose.position.y = transformacion.transform.translation.y
        pose.position.z = transformacion.transform.translation.z
        pose.orientation = transformacion.transform.rotation
        return pose

    def _ejecutar_waypoints_cartesianos(self, waypoints: list[Pose]) -> bool:
        """Planifica y ejecuta una trayectoria cartesiana a partir de una lista de poses."""
        if not self.cartesian_client.wait_for_service(timeout_sec=ESPERA_SERVICIO_S):
            self.get_logger().error("Servicio /compute_cartesian_path no disponible.")
            return False

        peticion = GetCartesianPath.Request()
        peticion.header.frame_id = SISTEMA_REFERENCIA
        peticion.group_name = self.group_name
        peticion.link_name = self.efector_final
        peticion.waypoints = waypoints
        peticion.max_step = PASO_CARTESIANO_M
        peticion.jump_threshold = UMBRAL_SALTO
        peticion.avoid_collisions = True

        respuesta = self._esperar(self.cartesian_client.call_async(peticion))
        if respuesta.fraction < FRACCION_MINIMA:
            self.get_logger().warn(f"Trayectoria incompleta: solo {respuesta.fraction*100:.1f}%")
            return False

        goal = ExecuteTrajectory.Goal()
        goal.trajectory = respuesta.solution
        goal_handle = self._esperar(self.execute_client.send_goal_async(goal))
        if not goal_handle.accepted:
            return False

        resultado = self._esperar(goal_handle.get_result_async()).result
        return resultado.error_code.val == MoveItErrorCodes.SUCCESS

    def mover_lineal(self, dx: float, dy: float, dz: float) -> bool:
        """Desplaza el efector final en línea recta según los incrementos (dx, dy, dz)."""
        pose_inicial = self._obtener_pose_actual()
        pose_objetivo = deepcopy(pose_inicial)
        pose_objetivo.position.x += dx
        pose_objetivo.position.y += dy
        pose_objetivo.position.z += dz

        return self._ejecutar_waypoints_cartesianos([pose_objetivo])

    def mover_circular(self, radio: float, puntos: int = PUNTOS_CIRCULO,
                       horario: bool = False) -> bool:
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
    """Ejecuta la secuencia joint, lineal y circular, publicando antes el tipo de cada una."""
    rclpy.init(args=args)
    nodo = PosicionRobot()

    print("Conexión establecida, Ctrl+C para salir")

    # Posición de partida, sin etiqueta: en una simulación recién lanzada el robot ya está
    # ahí y no se mueve; si no lo está, el analizador guarda este tramo como "unknown".
    print("\nMoviendo el robot a la posición inicial:")
    nodo.mover_articulaciones(POSICION_INICIAL)

    # Movimiento joint del robot
    print("\nMovimiento joint del robot")
    print("-----Posición inicial:", nodo.articulaciones_actuales())
    nodo.trajectory_type_pub.publish(String(data="joint"))
    nodo.mover_articulaciones(OBJETIVO_JOINT)
    print("Posición final:", nodo.articulaciones_actuales())

    # Movimiento lineal del robot (GetCartesianPath): ida y vuelta en el eje Y
    print("\nMovimiento lineal del robot")
    print("-----Posición inicial:", nodo.articulaciones_actuales())
    nodo.trajectory_type_pub.publish(String(data="linear"))
    nodo.mover_lineal(0.0, DESPLAZAMIENTO_LINEAL_IDA_Y, 0.0)
    nodo.mover_lineal(0.0, DESPLAZAMIENTO_LINEAL_VUELTA_Y, 0.0)
    print("Posición final:", nodo.articulaciones_actuales())

    # Movimiento circular del robot: un círculo en cada sentido
    print("\nMovimiento circular de la base del robot")
    print("-----Posición inicial:", nodo.articulaciones_actuales())
    nodo.trajectory_type_pub.publish(String(data="circular"))
    nodo.mover_circular(RADIO_CIRCULO_GRANDE, PUNTOS_CIRCULO, horario=False)
    nodo.mover_circular(RADIO_CIRCULO_PEQUENO, PUNTOS_CIRCULO, horario=True)
    print("Posición final:", nodo.articulaciones_actuales())

    nodo.ejecutor.shutdown()
    nodo.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
