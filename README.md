# OriginCar 车载网页驾驶台

在 RDK X3 上运行的 ROS 2 驾驶台，提供 HTTPS 视频、键盘和触屏操控、雷达点云与视频请求延迟曲线。仓库只包含车载应用及测试，底盘固件、ROS 驱动和设备凭据需要单独准备。

## 使用

在可信局域网中访问 `https://ubuntu.local:9061/`。首次验证请架空驱动轮，确认画面和底盘反馈正常后再解锁。W/S 前进和后退，A/D 转向，空格急停并锁定。点云用于观察周围环境，不会自动避障。

| 设置 | 默认值 | 范围 |
| --- | --- | --- |
| 速度上限 | 0.30 m/s | 0.05～0.65 m/s |
| 固定转角 | 15° | 左转最多 18°，右转最多 23° |
| 点云保留时长 | 1 秒 | 0.1～3 秒，步长 0.1 秒 |

## 修改和验证

- `index.html` 包含页面、操控事件、视频和点云渲染。网页由服务启动时读入，更新文件后需在锁车状态下重启网页服务。
- `server.py` 连接 HTTPS 和 ROS 2。`gate.py` 管理控制权、心跳与停车保护，`bridge.py` 将按键转换为速度和角速度。
- `native_camera.py` 切换摄像头原生分辨率，`drive_lidar.py` 缓存扫描和位姿。`wifi.py` 与 `wifi_web.py` 处理无线网络和 HTTPS 监听。

在 Linux 电脑的仓库根目录执行以下检查，无需连接小车。

```bash
python3 -m unittest discover
bash -n run.sh
```

## 车端环境

`origincar-drive.target` 通过 `origincar-drive@.service` 和 `run.sh` 启动 camera、base、lidar、web。现有配置使用以下路径和设备。

- 应用目录为 `/root/ch_ws/src/origincar_web_control`，ROS 环境为 `/opt/tros` 和 `/root/dev_ws/install`，仅本机通信，域 ID 为 87。
- 依赖 hobot_usb_cam、origincar_base、ydlidar_ros2_driver。换车时核对 run.sh 中的 USB 设备路径、转向限幅和 index.html 中的雷达安装参数。
- `/etc/origincar-drive/` 下的 password、可选 username、cert.pem 和 key.pem 由车端单独管理。请勿将密码或私钥提交到仓库。
