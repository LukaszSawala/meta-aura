"""robot_state_publisher for the Yahboom car, and optionally a joint_state_publisher."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    sim = LaunchConfiguration('sim')
    use_sim_time = LaunchConfiguration('use_sim_time')
    xacro_file = PathJoinSubstitution(
        [FindPackageShare('aura_yahboom_description'), 'urdf', 'yahboom.urdf.xacro'])
    description = ParameterValue(Command(['xacro ', xacro_file, ' sim:=', sim]), value_type=str)
    return LaunchDescription([
        DeclareLaunchArgument('sim', default_value='false', description='add the Gazebo plugins'),
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('joint_state_publisher', default_value='false',
                              description='zero joint states (the real car publishes none)'),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': description, 'use_sim_time': use_sim_time}]),
        Node(package='joint_state_publisher', executable='joint_state_publisher',
             parameters=[{'use_sim_time': use_sim_time}],
             condition=IfCondition(LaunchConfiguration('joint_state_publisher'))),
    ])
