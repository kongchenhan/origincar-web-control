#!/bin/bash
set -e
source /opt/tros/setup.bash
source /root/dev_ws/install/local_setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=87
if [ "$1" = base ]; then test -c /dev/ttyACM0; fi
case "$1" in
 camera)
    device=/dev/v4l/by-id/usb-Alcorlink_Corp._USB_2.0_Camera-video-index0
    size=1920x1080
    if [ -r /run/origincar-camera-size ]; then
        read -r size < /run/origincar-camera-size || size=1920x1080
    fi
    case "$size" in
        1920x1080|1280x720|640x480|640x360) ;;
        *) size=1920x1080 ;;
    esac
    exec python3 -u camera_watch.py "$device" ros2 launch hobot_usb_cam hobot_usb_cam.launch.py usb_image_width:="${size%x*}" usb_image_height:="${size#*x}" ;;
 base) exec ros2 launch origincar_base base_serial.launch.py akmcar:=false ;;
 lidar)
    test -c /dev/ydlidar
    prefix=$(ros2 pkg prefix ydlidar_ros2_driver)
    exec "$prefix/lib/ydlidar_ros2_driver/ydlidar_ros2_driver_node" --ros-args --params-file "$prefix/share/ydlidar_ros2_driver/params/ydlidar.yaml" ;;
 web) exec python3 -u server.py ;;
 *) exit 1 ;;
esac
