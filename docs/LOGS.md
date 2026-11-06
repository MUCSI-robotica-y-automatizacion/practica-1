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

### 6. Refactorización, estandarización y filtrado del suscriptor (`ur3e_data_analyzer.py`)
- **Ciclo de ejecución con `rclpy.spin()`**: Se eliminó el uso de `MultiThreadedExecutor` en hilo secundario y el muestreo por `time.sleep(0.5)` en [`ur3e_data_analyzer.py`](ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py), adoptando `rclpy.spin(node)` según la [documentación oficial de suscriptores en ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html) para procesar cada mensaje en tiempo real sin pérdida de muestras.
- **Definición de constantes y QoS**:
  - `JOINT_STATES_TOPIC = "/joint_states"`: Topic estándar publicado por el controlador [`joint_state_broadcaster` de `ros2_control`](https://control.ros.org/jazzy/doc/ros2_controllers/joint_state_broadcaster/doc/userdoc.html) y consumido por [`robot_state_publisher`](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/Using-URDF-with-Robot-State-Publisher-py.html).
  - `QOS_DEPTH = 10`: Profundidad de cola por defecto (`KEEP_LAST`) según las [políticas de Quality of Service (QoS) de ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html).
  - `JOINT_NAMES`: Lista ordenada de las 6 articulaciones del brazo UR3e (base a muñeca) extraída de [`ur3e_rg2.srdf`](ros_workspace/src/launcher_robots_lab_robotica/config/ur3e_rg2.srdf) y del paquete oficial [`ur_description`](https://docs.universal-robots.com/Universal_Robots_ROS2_Documentation/doc/ur_description/doc/index.html).
- **Filtrado y ordenación cinemática en `_callback`**: Dado que [`sensor_msgs/msg/JointState`](https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/JointState.html) utiliza listas paralelas sin orden cinemático garantizado y que el nodo [`rg2_driver`](ros_workspace/src/rg2_driver/rg2_driver/driver_action_server.py) también publica el estado de la pinza RG2 en `/joint_states`, se filtraron los mensajes entrantes para procesar y ordenar exclusivamente las 6 articulaciones del brazo UR3e.
- **Calidad de código y estándares**: Se unificó la nomenclatura en inglés siguiendo [PEP 8](https://peps.python.org/pep-0008/) (métodos y atributos privados con un guion bajo `_`), se incorporó tipado estático ([PEP 484](https://peps.python.org/pep-0484/)/[PEP 585](https://peps.python.org/pep-0585/)) y se documentaron el módulo, la clase y los métodos según [PEP 257](https://peps.python.org/pep-0257/).

### 7. Extracción de marca temporal y cálculo de velocidad y aceleración (`ur3e_data_analyzer.py`)
- **Modelo de datos con `@dataclass` (`JointKinematics`)**: Siguiendo la [documentación oficial de `dataclasses` en Python (PEP 557)](https://docs.python.org/3/library/dataclasses.html), se definió la clase `JointKinematics` para encapsular con tipado estricto la posición (`position`), velocidad (`velocity`) y aceleración (`acceleration`) de cada articulación dentro de un único diccionario `self._joint_kinematics`.
- **Extracción de marca de tiempo (`timestamp`)**: A partir del campo `msg.header.stamp` ([mensaje `std_msgs/msg/Header`](https://docs.ros.org/en/jazzy/p/std_msgs/msg/Header.html) y [tipo `builtin_interfaces/msg/Time`](https://docs.ros.org/en/jazzy/p/builtin_interfaces/msg/Time.html)), se convirtió el tiempo del mensaje a segundos mediante `sec + nanosec * 1e-9`.
- **Separación de responsabilidades y cálculo cinemático (`_update_kinematics`)**:
  - Se extrajo la lógica de actualización al método privado `_update_kinematics(msg, timestamp)` para mantener `_callback` limpio como método orquestador.
  - Dado que la [interfaz `sensor_msgs/msg/JointState`](https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/JointState.html) proporciona `position` y `velocity` (opcional) pero **no incluye aceleración**, se obtiene la velocidad desde `msg.velocity` (con derivada numérica $(q_k - q_{k-1}) / \Delta t$ como respaldo) y se calcula la aceleración articular mediante diferencias finitas hacia atrás $a_k = (v_k - v_{k-1}) / \Delta t$, verificando $\Delta t > 0$ para evitar divisiones por cero.
