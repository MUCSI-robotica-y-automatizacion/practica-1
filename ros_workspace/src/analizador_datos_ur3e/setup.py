from setuptools import find_packages, setup

package_name = 'analizador_datos_ur3e'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='laboratorio',
    maintainer_email='74154670+Dysaca22@users.noreply.github.com',
    description=(
        'ROS2 package for analyzing and recording UR3e robot joint kinematics '
        'and trajectories.'
    ),
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'ur3e_data_analyzer = analizador_datos_ur3e.ur3e_data_analyzer:main',
            'ur3e_trajectory_controller = analizador_datos_ur3e.ur3e_trajectory_controller:main',
        ],
    },
)
