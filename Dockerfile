# Scavenger Hunt API (Wilkes et al., "A Scavenger Hunt for Service Robots", ICRA 2021)
# ROS 1 Noetic image that builds scavenger_hunt_msgs + scavenger_hunt (catkin_tools)
# and runs a headless, self-terminating demo of the robot-side API against a
# local mock of the Scavenger Hunt website (docker/mock_server.py); no account
# or network access to the real website is needed.
#
# Build:
#   docker build -t scavenger_hunt_api .
# Run the demo (prints "[demo] RESULT: PASS" or "[demo] RESULT: FAIL"):
#   docker run --rm scavenger_hunt_api
# Interactive shell (workspace already sourced):
#   docker run --rm -it scavenger_hunt_api bash
# Use the real website instead (needs your own account):
#   roslaunch scavenger_hunt scavenger_hunt.launch config_path:=/path/to/your/config
FROM ros:noetic-ros-base-focal

ARG JOBS=3
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3-catkin-tools \
      ros-noetic-cv-bridge \
      ros-noetic-sensor-msgs \
      libcurl4-openssl-dev \
      libopencv-dev \
      python3-numpy \
      python3-opencv \
    && rm -rf /var/lib/apt/lists/*

COPY . /catkin_ws/src/scavenger_hunt_api
WORKDIR /catkin_ws
RUN . /opt/ros/noetic/setup.sh \
    && catkin config --extend /opt/ros/noetic --cmake-args -DCMAKE_BUILD_TYPE=Release \
    && catkin build --no-status -j${JOBS} -p1 \
    && chmod +x /catkin_ws/src/scavenger_hunt_api/docker/*.sh /catkin_ws/src/scavenger_hunt_api/docker/*.py

RUN useradd -m -s /bin/bash scav \
    && echo ". /catkin_ws/devel/setup.bash" >> /home/scav/.bashrc
USER scav
WORKDIR /home/scav
ENTRYPOINT ["/catkin_ws/src/scavenger_hunt_api/docker/entrypoint.sh"]
CMD ["/catkin_ws/src/scavenger_hunt_api/docker/run_demo.sh"]
