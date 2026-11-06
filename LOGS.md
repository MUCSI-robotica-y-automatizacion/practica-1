# Bitácora de Desarrollo · Práctica 1 (UR3e con ROS 2 Jazzy)

Documentación interna de la actividad:
- [Enunciado y tareas de la práctica](TASKS.md)
- [Documentación inicial del entorno](README-INITIAL.md)

---

## Registro de Actividades Realizadas

### 1. Incorporación y limpieza del repositorio base de la asignatura
- Se integró la estructura base del entorno de trabajo a partir del [repositorio oficial de la asignatura (`ros2_mucsi_26_27`)](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main), incluyendo la configuración de contenedores Docker ([`docker-compose.yml`](docker-compose.yml), [`dockerfiles/`](dockerfiles/)) y los paquetes base de simulación y control en [`ros_workspace/src/`](ros_workspace/src/) (`launcher_robots_lab_robotica` y `rg2_driver`).
- Se eliminaron del repositorio local los directorios `pictures/` y `ejemplos/` para mantener la estructura del proyecto limpia y centrada únicamente en los paquetes necesarios para la práctica.

### 2. Aislamiento del workspace y ajuste de dimensión de pantalla
- **Volúmenes de compilación**: En [`docker-compose.yml`](docker-compose.yml) se configuró el montaje exclusivo de [`ros_workspace/src`](ros_workspace/src) desde el host, aislando los directorios generados por `colcon` (`build/`, `install/` y `log/`) en volúmenes persistentes de Docker (`ros_workspace_build`, `ros_workspace_install`, `ros_workspace_log`).
- **Sesión gráfica y escalado de ventana**:
  - En [`entrypoint.sh`](entrypoint.sh) se añadieron las variables de entorno de sesión del usuario `laboratorio` y el inicio de KDE Plasma mediante `exec dbus-run-session -- startplasma-x11`.
  - En [`lab.sh`](lab.sh) y [`lab.ps1`](lab.ps1) se incorporaron los parámetros `resize=scale&view_clip=false` a la URL de noVNC para ajustar automáticamente las dimensiones del escritorio virtual a la pantalla del navegador.

### 3. Creación del paquete de ROS 2 (`analizador_datos_ur3e`)
- Siguiendo la [documentación oficial de ROS 2 Jazzy para la creación de paquetes](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Creating-Your-First-ROS2-Package.html), se creó el paquete [`analizador_datos_ur3e`](ros_workspace/src/analizador_datos_ur3e) dentro de [`ros_workspace/src/`](ros_workspace/src/) con tipo de construcción `ament_python`, licencia `Apache-2.0` y nodo base `ur3e_data_analyzer`:

```bash
ros2 pkg create \
  --build-type ament_python \
  --license Apache-2.0 \
  --dependencies rclpy sensor_msgs \
  --node-name ur3e_data_analyzer \
  analizador_datos_ur3e
```

### 4. Creación del suscriptor de posiciones y adición del script de movimiento
- **Suscriptor de posiciones ([`ur3e_data_analyzer.py`](ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py))**: Siguiendo la [documentación oficial de ROS 2 Jazzy para publicadores y suscriptores en Python](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html) y los ejemplos del [repositorio de la asignatura](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main), se implementó la clase `UR3EDataAnalyzer(Node)`, que se suscribe al topic `/joint_states` (`sensor_msgs/msg/JointState`) y almacena en tiempo real la posición de las 6 articulaciones del robot UR3e.
- **Control de movimiento ([`control_robot.py`](ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/control_robot.py))**: Se incorporó al paquete el script de control del robot procedente del [repositorio de la asignatura](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main) con la clase `ControlRobot(Node)` para la planificación y ejecución de movimientos con MoveIt 2.

### 5. Configuración de ejecutables y dependencias del paquete
- **Funciones de entrada (`main`)**: Se definió la función `main(args=None)` en [`ur3e_data_analyzer.py`](ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py) y en [`control_robot.py`](ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/control_robot.py) para permitir su invocación como ejecutables de ROS 2.
- **Puntos de entrada en [`setup.py`](ros_workspace/src/analizador_datos_ur3e/setup.py)**: Se registraron ambos nodos dentro de `console_scripts`:
  - `ur3e_data_analyzer = analizador_datos_ur3e.ur3e_data_analyzer:main`
  - `control_robot = analizador_datos_ur3e.control_robot:main`
- **Dependencias en [`package.xml`](ros_workspace/src/analizador_datos_ur3e/package.xml)**: Se completó el manifiesto del paquete añadiendo las dependencias utilizadas por ambos nodos (`rclpy`, `sensor_msgs`, `geometry_msgs`, `moveit_msgs`, `control_msgs`, `shape_msgs` y `tf2_ros`).