# Bitácora de Desarrollo · Práctica 1 (UR3e con ROS 2 Jazzy)

Documentación interna de la actividad:
- [Enunciado y tareas de la práctica](TASKS.md)
- [Documentación inicial del entorno](README-INITIAL.md)

---

## Registro de Actividades Realizadas

### 1. Incorporación y limpieza del repositorio base de la asignatura
- Se integró la estructura base del entorno de trabajo a partir del [repositorio oficial de la asignatura (`ros2_mucsi_26_27`)](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main), incluyendo la configuración de contenedores Docker ([archivo `docker-compose.yml`](../docker-compose.yml), [directorio `dockerfiles/`](../dockerfiles/)) y los paquetes base de simulación y control en [directorio `ros_workspace/src/`](../ros_workspace/src/) (`launcher_robots_lab_robotica` y `rg2_driver`).
- Se eliminaron del repositorio local los directorios `pictures/` y `ejemplos/` para mantener la estructura del proyecto limpia y centrada únicamente en los paquetes necesarios para la práctica.

### 2. Aislamiento del workspace y ajuste de dimensión de pantalla
- **Volúmenes de compilación**: En [archivo `docker-compose.yml`](../docker-compose.yml) se configuró el montaje exclusivo de [código fuente `ros_workspace/src`](../ros_workspace/src) desde el host, aislando los directorios generados por `colcon` (`build/`, `install/` y `log/`) en volúmenes persistentes de Docker (`ros_workspace_build`, `ros_workspace_install`, `ros_workspace_log`).
- **Sesión gráfica y escalado de ventana**:
  - En [script `entrypoint.sh`](../entrypoint.sh) se añadieron las variables de entorno de sesión del usuario `laboratorio` y el inicio de KDE Plasma mediante `exec dbus-run-session -- startplasma-x11`.
  - En [script `lab.sh`](../lab.sh) y [script `lab.ps1`](../lab.ps1) se incorporaron los parámetros `resize=scale&view_clip=false` a la URL de noVNC para ajustar automáticamente las dimensiones del escritorio virtual a la pantalla del navegador.

### 3. Creación del paquete de ROS 2 (`analizador_datos_ur3e`)
- Siguiendo la [documentación oficial de ROS 2 Jazzy para la creación de paquetes](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Creating-Your-First-ROS2-Package.html), se creó el [paquete `analizador_datos_ur3e`](../ros_workspace/src/analizador_datos_ur3e) dentro de [directorio `ros_workspace/src/`](../ros_workspace/src/) con tipo de construcción `ament_python`, licencia `Apache-2.0` y nodo base `ur3e_data_analyzer`:

```bash
ros2 pkg create \
  --build-type ament_python \
  --license Apache-2.0 \
  --dependencies rclpy sensor_msgs \
  --node-name ur3e_data_analyzer \
  analizador_datos_ur3e
```

### 4. Creación del suscriptor de posiciones y adición del script de movimiento
- **Suscriptor de posiciones ([nodo `ur3e_data_analyzer.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py))**: Siguiendo la [documentación oficial de ROS 2 Jazzy para publicadores y suscriptores en Python](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html) y los ejemplos del [repositorio de la asignatura](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main), se implementó la clase `UR3EDataAnalyzer(Node)`, que se suscribe al topic `/joint_states` (`sensor_msgs/msg/JointState`) y almacena en tiempo real la posición de las 6 articulaciones del robot UR3e.
- **Control de movimiento ([script `control_robot.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/control_robot.py))**: Se incorporó al paquete el script de control del robot procedente del [repositorio de la asignatura](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main) con la clase `ControlRobot(Node)` para la planificación y ejecución de movimientos con MoveIt 2.

### 5. Configuración de ejecutables y dependencias del paquete
- **Funciones de entrada (`main`)**: Se definió la función `main(args=None)` en [nodo `ur3e_data_analyzer.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py) y en [script `control_robot.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/control_robot.py) para permitir su invocación como ejecutables de ROS 2.
- **Puntos de entrada en [configuración `setup.py`](../ros_workspace/src/analizador_datos_ur3e/setup.py)**: Se completó la descripción del paquete y se registraron ambos nodos dentro de `console_scripts`:
  - `ur3e_data_analyzer = analizador_datos_ur3e.ur3e_data_analyzer:main`
  - `control_robot = analizador_datos_ur3e.control_robot:main`
- **Dependencias en [manifiesto `package.xml`](../ros_workspace/src/analizador_datos_ur3e/package.xml)**: Se completó el manifiesto del paquete añadiendo las dependencias utilizadas por ambos nodos (`rclpy`, `std_msgs`, `sensor_msgs`, `geometry_msgs`, `moveit_msgs`, `control_msgs`, `shape_msgs` y `tf2_ros`).

### 6. Refactorización, estandarización y filtrado del suscriptor (`ur3e_data_analyzer.py`)
- **Ciclo de ejecución con `rclpy.spin()`**: Se eliminó el uso de `MultiThreadedExecutor` en hilo secundario y el muestreo por `time.sleep(0.5)` en [nodo `ur3e_data_analyzer.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py), adoptando `rclpy.spin(node)` según la [documentación oficial de suscriptores en ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html) para procesar cada mensaje en tiempo real sin pérdida de muestras.
- **Definición de constantes y QoS**:
  - `JOINT_STATES_TOPIC = "/joint_states"`: Topic estándar publicado por el controlador [`joint_state_broadcaster` de `ros2_control`](https://control.ros.org/jazzy/doc/ros2_controllers/joint_state_broadcaster/doc/userdoc.html) y consumido por [nodo `robot_state_publisher`](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/Using-URDF-with-Robot-State-Publisher-py.html).
  - `QOS_DEPTH = 10`: Profundidad de cola por defecto (`KEEP_LAST`) según las [políticas de Quality of Service (QoS) de ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html).
  - `JOINT_NAMES`: Lista ordenada de las 6 articulaciones del brazo UR3e (base a muñeca) extraída de [configuración `ur3e_rg2.srdf`](../ros_workspace/src/launcher_robots_lab_robotica/config/ur3e_rg2.srdf) y del [paquete oficial `ur_description`](https://docs.universal-robots.com/Universal_Robots_ROS2_Documentation/doc/ur_description/doc/index.html).
- **Filtrado y ordenación cinemática en `_callback`**: Dado que la [interfaz `sensor_msgs/msg/JointState`](https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/JointState.html) utiliza listas paralelas sin orden cinemático garantizado y que el [nodo `rg2_driver`](../ros_workspace/src/rg2_driver/rg2_driver/driver_action_server.py) también publica el estado de la pinza RG2 en `/joint_states`, se filtraron los mensajes entrantes para procesar y ordenar exclusivamente las 6 articulaciones del brazo UR3e.
- **Calidad de código y estándares**: Se unificó la nomenclatura en inglés siguiendo [guía de estilo PEP 8](https://peps.python.org/pep-0008/) (métodos y atributos privados con un guion bajo `_`), se incorporó tipado estático ([estándar PEP 484](https://peps.python.org/pep-0484/)/[estándar PEP 585](https://peps.python.org/pep-0585/)) y se documentaron el módulo, la clase y los métodos según [convención PEP 257](https://peps.python.org/pep-0257/).

### 7. Extracción de marca temporal y cálculo de velocidad y aceleración (`ur3e_data_analyzer.py`)
- **Modelo de datos con `@dataclass` (`JointKinematics`)**: Siguiendo la [documentación oficial de `dataclasses` en Python (PEP 557)](https://docs.python.org/3/library/dataclasses.html), se definió la clase `JointKinematics` para encapsular con tipado estricto la posición (`position`), velocidad (`velocity`) y aceleración (`acceleration`) de cada articulación dentro de un único diccionario `self._joint_kinematics`.
- **Extracción de marca de tiempo (`timestamp`)**: A partir del campo `msg.header.stamp` ([mensaje `std_msgs/msg/Header`](https://docs.ros.org/en/jazzy/p/std_msgs/msg/Header.html) y [tipo `builtin_interfaces/msg/Time`](https://docs.ros.org/en/jazzy/p/builtin_interfaces/msg/Time.html)), se convirtió el tiempo del mensaje a segundos mediante `sec + nanosec * 1e-9`.
- **Separación de responsabilidades y cálculo cinemático (`_update_kinematics`)**:
  - Se extrajo la lógica de actualización al método privado `_update_kinematics(msg, timestamp)` para mantener `_callback` limpio como método orquestador.
  - Dado que la [interfaz `sensor_msgs/msg/JointState`](https://docs.ros.org/en/jazzy/p/sensor_msgs/msg/JointState.html) proporciona `position` y `velocity` (opcional) pero **no incluye aceleración**, se obtiene la velocidad desde `msg.velocity` (con derivada numérica $(q_k - q_{k-1}) / \Delta t$ como respaldo) y se calcula la aceleración articular mediante diferencias finitas hacia atrás $a_k = (v_k - v_{k-1}) / \Delta t$, verificando $\Delta t > 0$ para evitar divisiones por cero.

### 8. Detección de movimiento para ingesta inteligente (`ur3e_data_analyzer.py`)
- **Umbral de velocidad (`VELOCITY_THRESHOLD = 1e-3` rad/s)**:
  - Para evitar falsos positivos derivados de la precisión finita en coma flotante ([documentación de Python sobre aritmética IEEE 754](https://docs.python.org/3/tutorial/floatingpoint.html)), se definió una zona muerta de $\pm 0.001\text{ rad/s}$ en lugar de comparar directamente `velocity != 0.0`.
  - El valor `1e-3` mantiene coherencia con la tolerancia articular de `0.001` rad empleada en [script `ur3e_trajectory_controller.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_trajectory_controller.py) y representa ~0.3 % de la velocidad nominal del UR3e escalada al 10 % ($\sim 0.314\text{ rad/s}$ según [límites de `ur_description`](https://docs.universal-robots.com/Universal_Robots_ROS2_Documentation/doc/ur_description/doc/index.html) y [configuración `joint_limits.yaml`](../ros_workspace/src/launcher_robots_lab_robotica/config/joint_limits.yaml)), permitiendo capturar las rampas completas de aceleración y frenado.
- **Método `_is_moving()` y filtrado de periodos estáticos**:
  - Se implementó el método privado `_is_moving()` utilizando las [funciones integradas `any()` y `abs()` de Python](https://docs.python.org/3/library/functions.html#any) con evaluación en cortocircuito para comprobar si al menos una articulación supera `VELOCITY_THRESHOLD`.
  - En `_callback`, el filtro `if not self._is_moving(): return` se ejecuta después de `_update_kinematics()` para mantener actualizado `self._prev_timestamp` durante las pausas e ignorar los mensajes publicados a 500 Hz cuando el robot permanece estático.

### 9. Segmentación e identificación de trayectorias por eventos (`ur3e_data_analyzer.py`)
- **Identificación dual (`trajectory_id` y `trajectory_type`)**: En [nodo `ur3e_data_analyzer.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py) se asigna a cada movimiento un identificador incremental (`1, 2, 3...`) junto con su etiqueta de tipo (`"joint"`, `"linear"`, `"circular"`, o `"unknown"` por defecto), permitiendo registrar múltiples trayectorias incluso del mismo tipo sin sobrescritura.
- **Inicio de trayectoria guiado por eventos (`_type_callback`)**:
  - Se descartó el uso de un umbral temporal de parada (`STOP_TIME_THRESHOLD`) tras verificar empíricamente que las pausas de planificación de MoveIt 2 entre trayectorias consecutivas (`0.075` a `0.110` s) son muy cercanas a las variaciones de planificación de CPU en Docker (`0.040` s), lo que hacía frágil la segmentación por tiempo.
  - En su lugar, la suscripción al topic `TRAJECTORY_TYPE_TOPIC = "/trajectory_type"` ([mensaje `std_msgs/msg/String`](https://docs.ros.org/en/jazzy/p/std_msgs/msg/String.html)) incrementa directamente `self._trajectory_id`, inicializa el `TrajectoryRecord` correspondiente antes de cada ejecución y registra el evento con `self.get_logger().info()`, manteniendo un *fallback* automático (`"unknown"`) en `_record_sample` si el robot se mueve externamente (p. ej. desde RViz) sin publicación previa en el topic.
- **Acumulación en memoria sin bloqueo**: Las muestras en movimiento se almacenan en RAM durante el ciclo de 500 Hz creando copias del diccionario de estado ([tipo `dict` de Python](https://docs.python.org/3/library/stdtypes.html#dict)) para no introducir latencia de escritura en disco dentro de `_callback`.

### 10. Modularización de modelos de datos (`models.py`)
- **Desacoplamiento de estructuras de datos**: Se extrajeron los modelos de datos al [módulo `models.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/models.py) siguiendo el patrón modular de paquetes `ament_python` en ROS 2 y la [documentación oficial de `dataclasses` (PEP 557)](https://docs.python.org/3/library/dataclasses.html).
- **Jerarquía de clases cinemáticas**:
  - `JointKinematics`: Estado instantáneo (`position`, `velocity`, `acceleration`) de una articulación individual.
  - `TrajectorySample`: Instantánea temporal que vincula un `timestamp` con el diccionario de las 6 articulaciones (`dict[str, JointKinematics]`).
  - `TrajectoryRecord`: Contenedor de una trayectoria completa con su `trajectory_id`, `trajectory_type` y lista de muestras (`list[TrajectorySample] = field(default_factory=list)`).

### 11. Persistencia y exportación de trayectorias en formato CSV (`trajectory_storage.py`)
- **Módulo de exportación independiente y encapsulación POO**: Se implementó la función `save_trajectories_to_csv` en el [módulo `trajectory_storage.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/trajectory_storage.py), invocada a través del método público `node.export_data()` al cierre del nodo en `main()` para volcar a disco las trayectorias con muestras válidas en [`ros_workspace/src/analizador_datos_ur3e/data/`](../ros_workspace/src/analizador_datos_ur3e/data/) (directorio excluido en [archivo `.gitignore`](../.gitignore) para evitar versionar archivos de prueba).
- **Justificación del formato CSV ancho (*wide format*)**:
  - Se utilizaron los módulos estándar [librería `csv` (RFC 4180)](https://docs.python.org/3/library/csv.html) y [librería `pathlib`](https://docs.python.org/3/library/pathlib.html) para generar un archivo independiente `trajectory_<id>_<type>.csv` por cada trayectoria ejecutada.
  - Cada fila agrupa el `timestamp` seguido de `pos`, `vel` y `acc` de las 6 articulaciones en orden cinemático (19 columnas), siguiendo el estándar de registro de series temporales de [Universal Robots RTDE](https://www.universal-robots.com/articles/ur/interface-communication/real-time-data-exchange-rtde-guide/).

### 12. Implementación de las trayectorias Joint, Lineal y Circular (`ur3e_trajectory_controller.py`)
- **Integración y registro del controlador de trayectorias**:
  - Se consolidó el nodo de movimiento en [script `ur3e_trajectory_controller.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_trajectory_controller.py) (sustituyendo al script de ejemplo `control_robot.py`) y se actualizó su punto de entrada `ur3e_trajectory_controller = analizador_datos_ur3e.ur3e_trajectory_controller:main` en [configuración `setup.py`](../ros_workspace/src/analizador_datos_ur3e/setup.py).
- **Implementación de las 3 primitivas de movimiento con MoveIt 2**:
  - **Trayectoria Articular (`mover_articulaciones`)**: Planificación en el espacio articular mediante el cliente de acción `move_action` ([acción `moveit_msgs/action/MoveGroup`](https://docs.ros.org/en/jazzy/p/moveit_msgs/action/MoveGroup.html)) aplicando restricciones `JointConstraint` para desplazar las 6 articulaciones desde la configuración inicial `[0, -π/2, 0, -π/2, 0, 0]` hasta `[2.27, -1.12, 1.13, -1.62, -1.55, 0.0]` rad.
  - **Trayectoria Lineal (`mover_lineal` y `_ejecutar_waypoints_cartesianos`)**: Obtención de la pose actual del efector final (`wrist_3_link`) respecto a `world` mediante [librería `tf2_ros` (`Buffer.lookup_transform`)](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/Tf2/Writing-A-Tf2-Listener-Py.html), interpolación cartesiana en línea recta con paso `max_step = 0.005` m a través del servicio `/compute_cartesian_path` ([servicio `moveit_msgs/srv/GetCartesianPath`](https://docs.ros.org/en/jazzy/p/moveit_msgs/srv/GetCartesianPath.html)) y ejecución con `execute_trajectory` para realizar desplazamientos de `-0.30` m y `+0.35` m en el eje $Y$.
  - **Trayectoria Circular (`mover_circular`)**: Parametrización geométrica de una circunferencia completa en el plano $XY$ ($x = c_x + r\cos\theta$, $y = c_y + r\sin\theta$) discretizada en 36 *waypoints* manteniendo constante la altura $Z$ y la orientación del efector final, ejecutando dos trazados circulares de radios `0.10` m (antihorario) y `0.05` m (horario).
- **Sincronización y etiquetado con `/trajectory_type`**:
  - Se incorporó en `PosicionRobot` un publicador al topic `/trajectory_type` ([mensaje `std_msgs/msg/String`](https://docs.ros.org/en/jazzy/p/std_msgs/msg/String.html)) que emite `"joint"`, `"linear"` y `"circular"` inmediatamente antes de cada bloque de movimiento en `main()`.
  - Se verificó en simulación la segmentación automática y exportación de los tres archivos diferenciados en [`ros_workspace/src/analizador_datos_ur3e/data/`](../ros_workspace/src/analizador_datos_ur3e/data/): `trajectory_1_joint.csv` (3.921 muestras), `trajectory_2_linear.csv` (908 muestras) y `trajectory_3_circular.csv` (2.457 muestras).

### 13. Creación del paquete de interfaces y mensaje ROS 2 personalizado (`ur3e_interfaces`)
- **Arquitectura de paquete de interfaces (`ament_cmake`)**:
  - Siguiendo la [documentación oficial de ROS 2 Jazzy para la creación de interfaces `.msg` personalizadas](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Custom-ROS2-Interfaces.html), dado que el generador IDL `rosidl_default_generators` requiere compilación CMake, se creó el paquete dedicado [paquete `ur3e_interfaces`](../ros_workspace/src/ur3e_interfaces) en `ros_workspace/src/` configurado mediante [archivo `CMakeLists.txt`](../ros_workspace/src/ur3e_interfaces/CMakeLists.txt) y [manifiesto `package.xml`](../ros_workspace/src/ur3e_interfaces/package.xml).
- **Definición del mensaje [`JointKinematicState.msg`](../ros_workspace/src/ur3e_interfaces/msg/JointKinematicState.msg)**:
  - Se diseñó la estructura del mensaje para empaquetar y transmitir simultáneamente la marca temporal (`float64 timestamp`), el tipo de trayectoria activa (`string trajectory_type`), la lista ordenada de articulaciones (`string[] joint_names`) y los vectores calculados de posición (`float64[] positions`), velocidad (`float64[] velocities`) y aceleración (`float64[] accelerations`).
- **Publicación en tiempo real desde `UR3EDataAnalyzer` ([nodo `ur3e_data_analyzer.py`](../ros_workspace/src/analizador_datos_ur3e/analizador_datos_ur3e/ur3e_data_analyzer.py))**:
  - Se declaró la dependencia `<depend>ur3e_interfaces</depend>` en [manifiesto `package.xml`](../ros_workspace/src/analizador_datos_ur3e/package.xml) y se añadió el publicador al topic `JOINT_KINEMATICS_TOPIC = "/joint_kinematics"`.
  - A través del método privado `_publish_kinematics(timestamp)`, el nodo emite una instancia de `JointKinematicState` cada vez que registra una muestra en movimiento (`_is_moving() == True`), verificándose su recepción en tiempo real mediante `ros2 topic echo /joint_kinematics --once`.

### 14. Revisión de calidad y robustez de arranque y cierre (`ur3e_trajectory_controller.py`, `ur3e_data_analyzer.py`)
- **Limpieza guiada por los linters del paquete**: Siguiendo la recomendación de la [guía de estilo de código de ROS 2](https://docs.ros.org/en/jazzy/The-ROS2-Project/Contributing/Code-Style-Language-Versions.html) de comprobar el estilo dentro de las pruebas del paquete, se revisó el código con `ament_flake8` y `ament_pep257` (ejecutados por `colcon test`). Se completaron los docstrings que faltaban, se sustituyeron valores literales por constantes con nombre y se ajustaron las líneas al máximo de 99 caracteres que fija la configuración de `ament_flake8`.
- **Espera a los servidores de MoveIt 2 antes del primer movimiento**:
  - Al ejecutar la secuencia completa desde una simulación recién iniciada, el controlador quedaba bloqueado en la primera trayectoria. El objetivo enviado antes de que el cliente de acción descubriera a su servidor se perdía, y el nodo esperaba indefinidamente una respuesta.
  - Se restauraron en `PosicionRobot.__init__` las llamadas `wait_for_server()` de `move_group_client` y `execute_client`, presentes en el `control_robot.py` del [repositorio de la asignatura](https://github.com/ignacioDeusto/ros2_mucsi_26_27/tree/main) y en el [tutorial oficial de clientes de acción en Python de ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/Writing-an-Action-Server-Client/Py.html), y que se habían perdido al renombrar el script (commit `0dc9aab`).
  - Se verificó con seis ejecuciones por versión: tres bloqueos sin la espera y ninguno con ella.
- **Exportación de los CSV en cualquier cierre con `Ctrl+C`**:
  - Se comprobó que el analizador solo exportaba las trayectorias en 2 de cada 10 cierres. `Ctrl+C` puede interrumpir `rclpy.spin()` con excepciones distintas de `KeyboardInterrupt`, como `ExternalShutdownException` o un `RCLError` cuando el contexto ya se ha apagado, y en esos casos no se llegaba a `node.export_data()`.
  - Siguiendo el [ejemplo oficial `listener.py` de `examples_rclpy_executors`](https://github.com/ros2/examples/blob/jazzy/rclpy/executors/examples_rclpy_executors/listener.py), se capturan ambas excepciones y la exportación, la destrucción del nodo y el apagado pasan a un bloque `finally` ([acciones de limpieza en Python](https://docs.python.org/3/tutorial/errors.html#defining-clean-up-actions)).
  - Se verificó la exportación de las tres trayectorias en 12 de 12 cierres, sin trazas de error.
