# Práctica 1 · Análisis Cinemático del UR3e

Proyecto de **Robótica y Automatización Inteligente** (MUCSI) para el control de trayectorias, extracción en tiempo real y análisis de datos cinemáticos de un brazo robótico **UR3e** utilizando **ROS 2 Jazzy** y **MoveIt 2**.

## Documentación

- [Enunciado y tareas de la práctica](docs/TASKS.md)
- [Bitácora de desarrollo](docs/LOGS.md)
- [Documentación base del entorno Docker/ROS 2](docs/README-INITIAL.md)

## Arquitectura del Proyecto

```text
ros_workspace/src/
├── analizador_datos_ur3e/                  # Paquete principal de la práctica (ament_python)
│   ├── analizador_datos_ur3e/
│   │   ├── models.py                       # Modelos de datos cinemáticos (@dataclass)
│   │   ├── trajectory_storage.py           # Exportación de trayectorias a formato CSV ancho
│   │   ├── ur3e_data_analyzer.py           # Nodo suscriptor de /joint_states y publicador de /joint_kinematics
│   │   └── ur3e_trajectory_controller.py   # Nodo de planificación y ejecución de trayectorias (MoveIt 2)
│   └── data/                               # Archivos CSV generados por trayectoria (ignorados en Git)
├── ur3e_interfaces/                        # Paquete de interfaces personalizadas (ament_cmake)
│   └── msg/
│       └── JointKinematicState.msg         # Mensaje ROS 2 con posición, velocidad y aceleración simultáneas
├── launcher_robots_lab_robotica/           # Lanzadores, URDF y configuración MoveIt 2 del laboratorio
└── rg2_driver/                             # Driver de acción para la pinza OnRobot RG2
```

## Puesta en Marcha y Ejecución

En Windows sustituye `bash ./lab.sh` por `.\lab.bat`.

### 0. Clonar el repositorio

```bash
git clone https://github.com/MUCSI-robotica-y-automatizacion/practica-1.git
cd practica-1
```

El entorno necesita Docker con `docker compose` v2. Si no lo tienes, instálalo con `bash ./lab.sh instalar-docker`.

### 1. Iniciar el entorno y compilar

Desde la raíz del repositorio, levanta el contenedor Docker (abre automáticamente el escritorio virtual en `http://localhost:6081`, contraseña `laboratorio`):

```bash
bash ./lab.sh iniciar
```

Si realizas cambios en `setup.py` o `package.xml`, recompila el workspace:

```bash
bash ./lab.sh compilar
```

### 2. Lanzar la simulación del UR3e (Terminal 1)

```bash
bash ./lab.sh sim 203
```

### 3. Ejecutar el nodo analizador de datos (Terminal 2)

Abre una terminal en el contenedor y lanza el suscriptor (al detenerlo con `Ctrl+C` exportará automáticamente las trayectorias registradas a `ros_workspace/src/analizador_datos_ur3e/data/`):

```bash
bash ./lab.sh terminal
ros2 run analizador_datos_ur3e ur3e_data_analyzer
```

### 4. Ejecutar el nodo de movimiento del robot (Terminal 3)

En otra terminal dentro del contenedor, lanza la secuencia de movimiento (articular, lineal y circular):

```bash
bash ./lab.sh terminal
ros2 run analizador_datos_ur3e ur3e_trajectory_controller
```

Si MoveIt 2 aún no ha terminado de arrancar, el nodo muestra `Waiting for MoveIt (move_group)...` y espera a que esté disponible antes de mover el robot.

> **Antes de repetir la secuencia**, reinicia la simulación (paso 2) y el analizador (paso 3). El controlador parte de la posición inicial de la simulación; si el robot quedó en otra pose tras una ejecución anterior, el movimiento hasta esa posición se graba como una trayectoria extra `unknown` y desplaza la numeración de los CSV.

*(Opcional)* Para inspeccionar en tiempo real el mensaje personalizado `ur3e_interfaces/msg/JointKinematicState` publicado durante el movimiento:

```bash
ros2 topic echo /joint_kinematics --once
```

### 5. Detener el entorno

```bash
bash ./lab.sh parar
```

## Estado de Desarrollo

- [x] Entorno ROS 2 Jazzy en Docker y simulación del UR3e verificados.
- [x] Paquete `analizador_datos_ur3e` configurado con sus dependencias y ejecutables.
- [x] Suscripción a `/joint_states` y lectura de posiciones articulares (`ur3e_data_analyzer`).
- [x] Nodo de movimiento con MoveIt 2 integrado (`ur3e_trajectory_controller`).
- [x] Extracción de velocidad y marca de tiempo (`timestamp`).
- [x] Cálculo numérico de aceleración articular y almacenamiento diferenciado en CSV (`models.py`, `trajectory_storage.py`).
- [x] Reto opcional: Ingesta inteligente de datos únicamente cuando el robot está en movimiento.
- [x] Ejecución y etiquetado de las 3 trayectorias en `ur3e_trajectory_controller.py` (articular, lineal y circular).
- [x] Reto opcional: Mensaje ROS 2 personalizado (`JointKinematicState.msg`).
- [x] Revisión de calidad con `ament_flake8` y `ament_pep257`, espera a MoveIt 2 antes del primer movimiento y exportación de los CSV en cualquier cierre con `Ctrl+C`.
