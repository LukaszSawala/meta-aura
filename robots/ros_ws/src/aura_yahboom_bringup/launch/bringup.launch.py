"""
Everything the Yahboom car needs on the VM.

Start the micro-ROS agent first (robots/yahboom/README.md), or aura_sim's yahboom.launch.py for
the simulated car and then this with sim:=true.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import UnlessCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    sim = LaunchConfiguration('sim')
    share = FindPackageShare('aura_yahboom_bringup')
    description = PathJoinSubstitution(
        [FindPackageShare('aura_yahboom_description'), 'launch', 'description.launch.py'])
    return LaunchDescription([
        DeclareLaunchArgument('sim', default_value='false',
                              description='true: aura_sim already runs the model; sim time'),
        DeclareLaunchArgument('cmd_vel_timeout', default_value='0.5'),
        # the real car publishes no joint states, so the wheels get fixed zero joints
        IncludeLaunchDescription(description,
                                 launch_arguments={'joint_state_publisher': 'true'}.items(),
                                 condition=UnlessCondition(sim)),
        Node(package='robot_localization', executable='ekf_node', name='ekf_filter_node',
             output='screen',
             parameters=[PathJoinSubstitution([share, 'config', 'ekf.yaml']),
                         {'use_sim_time': sim}]),
        Node(package='aura_yahboom_bringup', executable='cmd_vel_timeout', output='screen',
             parameters=[{'timeout': LaunchConfiguration('cmd_vel_timeout'),
                          'use_sim_time': sim}]),
    ])
