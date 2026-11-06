#!/usr/bin/python3

import rclpy
import time
import threading

from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor


from sensor_msgs.msg import JointState
from tf2_ros import Buffer, TransformListener

SISTEMA_REFERENCIA = "world"  # En ROS 2 el sistema de referencia raíz del robot es "world"
GRUPO = "robot"
EFECTOR_FINAL = "wrist_3_link"
ARTICULACIONES = ["shoulder_pan_joint", "shoulder_lift_joint", "elbow_joint",
                  "wrist_1_joint", "wrist_2_joint", "wrist_3_joint"]
FACTOR_ESCALA = 0.1  # Velocidad y aceleración máximas (fracción de las máximas del robot)


class UR3EDataAnalyzer(Node):
    def __init__(self, id_robot: str = "") -> None:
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
        self.__estado_articulaciones = {}
        
        self.create_subscription(JointState, "/joint_states", self.__cb_joint_states, 10)

        # El siguiente código es para que se ejecute continuamente y no solo imprima una vez la salida y se cierre
        self.ejecutor = MultiThreadedExecutor()
        self.ejecutor.add_node(self)
        threading.Thread(target=self.ejecutor.spin, daemon=True).start()

        while not all(j in self.__estado_articulaciones for j in self.articulaciones):
                    time.sleep(0.05)

    def __cb_joint_states(self, msg: JointState) -> None:
        for nombre, posicion in zip(msg.name, msg.position):
            self.__estado_articulaciones[nombre] = posicion

    def articulaciones_actuales(self) -> list:
        return [self.__estado_articulaciones[j] for j in self.articulaciones]


def main(args=None):
    rclpy.init(args=args)
    nodo = UR3EDataAnalyzer()

    print("Conexión establecida, Ctrl+C para salir")

    try:
        while rclpy.ok():
            print(nodo.articulaciones_actuales())
            time.sleep(0.5) 
    except KeyboardInterrupt:
        print("\nFinalizando el script de lectura...")


    nodo.ejecutor.shutdown()
    nodo.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()

