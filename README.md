# Práctica 1 · Análisis cinemático del UR3e

Práctica de **Robótica y Automatización Inteligente** para la extracción y el
análisis de datos cinemáticos de un robot UR3e utilizando ROS 2 Jazzy.

## Documentación de la actividad

- [Enunciado y tareas](TASKS.md)
- [Documentación inicial del entorno](README-INITIAL.md)

## Estado del proyecto

- [x] Entorno ROS 2 Jazzy ejecutándose con Docker.
- [x] Simulación del UR3e verificada.
- [x] Workspace separado del sistema de archivos del host.
- [x] Paquete propio creado: `analizador_datos_ur3e`.
- [x] Nodo inicial creado: `ur3e_data_analyzer`.
- [ ] Suscripción a `/joint_states`.
- [ ] Extracción de posición, velocidad y timestamp.
- [ ] Cálculo y almacenamiento de la aceleración.
- [ ] Ejecución y separación de datos de las trayectorias lineal, articular y circular.

## Estructura del workspace

El código fuente se conserva en el repositorio:

```text
ros_workspace/
└── src/
    ├── analizador_datos_ur3e/       # Desarrollo de la práctica
    ├── launcher_robots_lab_robotica/ # Infraestructura del laboratorio
    └── rg2_driver/                  # Driver de la pinza RG2
```

Solo `ros_workspace/src` se monta desde el host. Los directorios generados por
ROS 2 se almacenan en volúmenes Docker definidos en
[`docker-compose.override.yml`](docker-compose.override.yml):

```text
build/   # Artefactos de compilación
install/ # Paquetes instalados
log/     # Logs de colcon
```

De esta forma, `build`, `install` y `log` no aparecen en el directorio local ni
se añaden al repositorio.

## Puesta en marcha

Desde la raíz del repositorio:

```bash
bash ./lab.sh iniciar
```

El comando construye la imagen, crea el contenedor y compila el workspace en la
primera ejecución. Para recompilar después de modificar el código:

```bash
bash ./lab.sh compilar
```

Para abrir una terminal dentro del contenedor:

```bash
bash ./lab.sh terminal
```

Para lanzar la simulación del robot 203:

```bash
bash ./lab.sh sim 203
```

También están disponibles los robots `204`, `205` y `206`, además de las
escenas dobles `203-204` y `205-206`.

## Paquete y nodo

El paquete de la práctica se llama `analizador_datos_ur3e` y contiene el nodo
principal `ur3e_data_analyzer`. Se creó con:

```bash
ros2 pkg create \
  --build-type ament_python \
  --license Apache-2.0 \
  --dependencies rclpy sensor_msgs \
  --node-name ur3e_data_analyzer \
  analizador_datos_ur3e
```

Las dependencias iniciales son:

- `rclpy`: permite crear y ejecutar nodos ROS 2 en Python.
- `sensor_msgs`: proporciona el mensaje `JointState`, publicado por el robot.

El nodo es todavía una plantilla estructural; la lógica de suscripción y
procesamiento se implementará en los siguientes pasos.

## Verificación del paquete

Después de compilar, entra en el contenedor:

```bash
bash ./lab.sh terminal
```

Activa ROS 2 y el workspace:

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros_workspace/install/setup.bash
```

Comprueba que el paquete está disponible:

```bash
ros2 pkg list | grep analizador_datos_ur3e
```

La salida esperada es:

```text
analizador_datos_ur3e
```

## Siguiente paso

Implementar la suscripción del nodo a `/joint_states` y verificar que recibe
mensajes de tipo `sensor_msgs/msg/JointState`. El procesamiento de aceleración,
la clasificación de trayectorias y el almacenamiento de resultados se añadirá
progresivamente, manteniendo una estructura orientada a objetos y siguiendo
PEP 8.
