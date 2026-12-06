"""Gazebo Fortress with a world from aura_sim/worlds and the Yahboom car, on the car's topics."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument, ExecuteProcess,
                            IncludeLaunchDescription, SetEnvironmentVariable)
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def worlds_data_dir():
    # Generated world models live in robots/data/worlds (not committed). With --symlink-install
    # this file links into the source tree, which locates the repo; AURA_WORLDS overrides.
    if 'AURA_WORLDS' in os.environ:
        return os.environ['AURA_WORLDS']
    here = os.path.dirname(os.path.realpath(__file__))  # robots/ros_ws/src/aura_sim/launch
    return os.path.realpath(os.path.join(here, '..', '..', '..', '..', 'data', 'worlds'))


def generate_launch_description():
    sim_share = FindPackageShare('aura_sim')
    # a list concatenates: <share>/worlds/<world>.sdf
    world = [PathJoinSubstitution([sim_share, 'worlds', LaunchConfiguration('world')]), '.sdf']
    bridge_config = PathJoinSubstitution([sim_share, 'config', 'yahboom_bridge.yaml'])
    description = PathJoinSubstitution(
        [FindPackageShare('aura_yahboom_description'), 'launch', 'description.launch.py'])
    # package:// mesh URIs resolve against the parent of the package's share directory
    meshes_root = os.path.dirname(get_package_share_directory('aura_yahboom_description'))
    headless = LaunchConfiguration('headless')
    verbosity = LaunchConfiguration('verbosity')
    return LaunchDescription([
        DeclareLaunchArgument('world', default_value='apartment', description='apartment, empty'),
        DeclareLaunchArgument('headless', default_value='false', description='server only'),
        DeclareLaunchArgument('verbosity', default_value='1', description='Gazebo log level 0-4'),
        # spawn: within 0.3 m of the phone's path during the scan (so inside the flat), the point
        # farthest from obstacles 6-50 cm above the floor: 0.59 m clear
        DeclareLaunchArgument('x', default_value='-6.17'),
        DeclareLaunchArgument('y', default_value='2.62'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        DeclareLaunchArgument('software_gl', default_value='true',
                              description='Mesa software OpenGL for rendering sensors'),
        # In this VMware VM the lidar renders nothing on the virtual GPU's OpenGL (ranges all inf
        # with ogre2, all 0.12 with ogre); software OpenGL renders correctly (status.md 2026-12-07)
        SetEnvironmentVariable('LIBGL_ALWAYS_SOFTWARE', '1',
                               condition=IfCondition(LaunchConfiguration('software_gl'))),
        AppendEnvironmentVariable('IGN_GAZEBO_RESOURCE_PATH', meshes_root),
        AppendEnvironmentVariable('IGN_GAZEBO_RESOURCE_PATH', worlds_data_dir()),
        ExecuteProcess(cmd=['ign', 'gazebo', '-r', '-s', '-v', verbosity, world], output='screen',
                       condition=IfCondition(headless)),
        ExecuteProcess(cmd=['ign', 'gazebo', '-r', '-v', verbosity, world], output='screen',
                       condition=UnlessCondition(headless)),
        IncludeLaunchDescription(description,
                                 launch_arguments={'sim': 'true', 'use_sim_time': 'true'}.items()),
        Node(package='ros_gz_sim', executable='create', output='screen',
             arguments=['-name', 'yahboom', '-topic', 'robot_description',
                        '-x', LaunchConfiguration('x'), '-y', LaunchConfiguration('y'),
                        '-z', '0.01', '-Y', LaunchConfiguration('yaw')]),
        Node(package='ros_gz_bridge', executable='parameter_bridge', output='screen',
             parameters=[{'config_file': bridge_config}]),
    ])
