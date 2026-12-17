#!/bin/bash
# Source ROS Noetic and the catkin workspace, then run the given command.
set -e
# shellcheck disable=SC1091
. /opt/ros/noetic/setup.bash
# shellcheck disable=SC1091
. /catkin_ws/devel/setup.bash
exec "$@"
