# ROS Humble ARM64 runtime for SDK 367f940; build using the extracted install directory.
FROM ros:humble@sha256:3a3534452e220255701ed0ec557dd5f8eb6d085aa4a1ab9d41460a83a975249b
COPY . /opt/phorce-rev13/
RUN chmod -R a+rX /opt/phorce-rev13 && chmod +x /opt/phorce-rev13/agx_phorce_bridge/lib/agx_phorce_bridge/phorce_monitor \
    /opt/phorce-rev13/agx_soem_session/lib/agx_soem_session/agx_ecat_smoke \
    /opt/phorce-rev13/agx_motion_slot/lib/agx_motion_slot/motion_action_server \
    && printf '%s\n' '#!/bin/bash' 'source /opt/ros/humble/setup.bash' \
       'source /opt/phorce-rev13/local_setup.bash' 'exec "$@"' > /usr/local/bin/phorce-rev13-env \
    && chmod 0755 /usr/local/bin/phorce-rev13-env
ENV ROS_LOG_DIR=/tmp/ros-log ROS_DOMAIN_ID=77 ROS_LOCALHOST_ONLY=1
ENTRYPOINT ["/usr/local/bin/phorce-rev13-env"]
CMD ["python3", "-m", "phorce.cli", "--help"]
