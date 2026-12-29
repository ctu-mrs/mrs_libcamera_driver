import os
import re

from ament_index_python.packages import get_package_share_directory

from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.launch_description import LaunchDescription
from launch.substitutions import EnvironmentVariable, LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import ComposableNodeContainer
from launch_ros.descriptions import ComposableNode, ParameterValue

from mrs_lib import component_container

README_URL = 'https://github.com/ctu-mrs/mrs_libcamera_driver/tree/ros2#converting-an-old-configuration'


def check_config(context, config):
    """Stop the launch if the file has the old format, its values would be ignored."""
    path = config.perform(context)
    if not os.path.isfile(path):
        return
    with open(path) as file:
        if re.search(r'^(libcamera_driver|libcamera_ros_driver):', file.read(), re.MULTILINE):
            raise RuntimeError(f'"{path}" has the old configuration format. How to convert it: {README_URL}')


def generate_launch_description() -> LaunchDescription:
    """
    Generate a launch description with two camera nodes in one container.

    Returns
    -------
        LaunchDescription: the launch description

    """
    config_dir = os.path.join(get_package_share_directory('mrs_libcamera_driver'), 'config')
    executable, arguments = component_container('single-threaded', isolated=True)

    uav_name = LaunchConfiguration('uav_name')
    use_sim_time = LaunchConfiguration('use_sim_time')

    launch_arguments = []
    config_checks = []
    camera_nodes = []
    for side, default_name in (('left', 'front'), ('right', 'back')):
        name = LaunchConfiguration(f'{side}_name')
        launch_arguments += [
            DeclareLaunchArgument(
                f'{side}_name', default_value=default_name,
                description='suffix of the node and frame names: rpi_camera_SUFFIX'),
            DeclareLaunchArgument(
                f'{side}_custom_config', default_value=os.path.join(config_dir, f'camera_{side}.yaml'),
                description='parameter file that overrides the default configuration and selects the camera'),
            DeclareLaunchArgument(
                f'{side}_calib_url', default_value='',
                description='URL of the calibration file, such as file:///path/to/calib.yaml'),
        ]
        # an absolute path replaces the working directory
        custom_config = PathJoinSubstitution([EnvironmentVariable('PWD'), LaunchConfiguration(f'{side}_custom_config')])
        config_checks.append(OpaqueFunction(function=check_config, args=[custom_config]))
        camera_nodes.append(ComposableNode(
            package='mrs_libcamera_driver',
            plugin='camera::CameraNode',
            namespace=uav_name,
            name=['rpi_camera_', name],
            parameters=[
                os.path.join(config_dir, 'default.yaml'),
                custom_config,
                {
                    'use_sim_time': use_sim_time,
                    'frame_id': [uav_name, '/rpi_camera_', name],
                    'camera_info_url': ParameterValue(LaunchConfiguration(f'{side}_calib_url'), value_type=str),
                },
            ],
            extra_arguments=[{'use_intra_process_comms': True}],
        ))

    return LaunchDescription([
        DeclareLaunchArgument(
            'uav_name', default_value=os.getenv('UAV_NAME', 'uav1'),
            description='namespace of the nodes'),
        DeclareLaunchArgument('use_sim_time', default_value=os.getenv('USE_SIM_TIME', 'false')),
        DeclareLaunchArgument('log_level', default_value='info'),
        *launch_arguments,
        *config_checks,
        ComposableNodeContainer(
            namespace=uav_name,
            name='rpi_camera_stereo_container',
            package='rclcpp_components',
            executable=executable,
            arguments=arguments + ['--ros-args', '--log-level', LaunchConfiguration('log_level')],
            parameters=[{'use_sim_time': use_sim_time}],
            composable_node_descriptions=camera_nodes,
            output='screen',
        ),
    ])
