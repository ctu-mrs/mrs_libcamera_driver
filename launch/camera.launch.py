import os
import re

from ament_index_python.packages import get_package_share_directory

from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description import LaunchDescription
from launch.substitutions import EnvironmentVariable, LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import ComposableNodeContainer, LoadComposableNodes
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
    Generate a launch description with one camera node.

    Returns
    -------
        LaunchDescription: the launch description

    """
    default_config = os.path.join(
        get_package_share_directory('mrs_libcamera_driver'), 'config', 'default.yaml')
    executable, arguments = component_container('single-threaded', isolated=True)

    uav_name = LaunchConfiguration('uav_name')
    suffix = LaunchConfiguration('suffix')
    standalone = LaunchConfiguration('standalone')
    use_sim_time = LaunchConfiguration('use_sim_time')

    # an absolute path replaces the working directory
    custom_config = PathJoinSubstitution([EnvironmentVariable('PWD'), LaunchConfiguration('custom_config')])

    camera_node = ComposableNode(
        package='mrs_libcamera_driver',
        plugin='camera::CameraNode',
        namespace=uav_name,
        name=['rpi_camera_', suffix],
        parameters=[
            default_config,
            custom_config,
            {
                'use_sim_time': use_sim_time,
                'frame_id': [uav_name, '/rpi_camera_', suffix],
                'camera_info_url': ParameterValue(LaunchConfiguration('calib_url'), value_type=str),
            },
        ],
        extra_arguments=[{'use_intra_process_comms': True}],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'uav_name', default_value=os.getenv('UAV_NAME', 'uav1'),
            description='namespace of the node'),
        DeclareLaunchArgument(
            'suffix', default_value='front',
            description='suffix of the node, frame and container names: rpi_camera_SUFFIX'),
        DeclareLaunchArgument(
            'custom_config', default_value=default_config,
            description='parameter file that overrides the default configuration'),
        DeclareLaunchArgument(
            'calib_url', default_value=os.getenv('CALIB_URL', ''),
            description='URL of the calibration file, such as file:///path/to/calib.yaml'),
        DeclareLaunchArgument(
            'standalone', default_value='true',
            description='start a container for the node instead of using "container_name"'),
        DeclareLaunchArgument(
            'container_name', default_value='',
            description='existing container to load the node into, if not standalone'),
        DeclareLaunchArgument('use_sim_time', default_value=os.getenv('USE_SIM_TIME', 'false')),
        DeclareLaunchArgument('log_level', default_value='info'),
        OpaqueFunction(function=check_config, args=[custom_config]),
        ComposableNodeContainer(
            namespace=uav_name,
            name=['rpi_camera_', suffix, '_container'],
            package='rclcpp_components',
            executable=executable,
            arguments=arguments + ['--ros-args', '--log-level', LaunchConfiguration('log_level')],
            parameters=[{'use_sim_time': use_sim_time}],
            composable_node_descriptions=[camera_node],
            output='screen',
            condition=IfCondition(standalone),
        ),
        LoadComposableNodes(
            target_container=LaunchConfiguration('container_name'),
            composable_node_descriptions=[camera_node],
            condition=UnlessCondition(standalone),
        ),
    ])
