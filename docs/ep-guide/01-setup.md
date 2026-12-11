# 1　检查硬件、SDK 和样片

[返回指南目录](../bm1684x-pcie-ep-guide.md)

通过串口、ADB 或 SSH 登录 RK3588。先确认主控能识别已安装的卡，再检查运行和编译所需的软件。实际装卡位置、PCIe 通道和配套驱动版本请按设备厂商提供的配置核对。

```bash
lsmod | grep -w bmsophon
lspci -nnk -d 1f1c:1686
ls -l /dev/bm-sophon[0-9]*
bm-smi --noloop
command -v bmrt_test ffmpeg ffprobe cmake g++ python3
ldd "$(command -v bmrt_test)"
ffmpeg -hide_banner -decoders 2>&1 | grep -E 'h264_bm|hevc_bm'
```

用 `lspci` 查看每张卡是否绑定 `bmdrv`，用 `bm-smi` 核对卡数和状态，并确认当前账号可读写相应设备节点。构建需要 CMake 3.13+、C++11、Python 3.9+、libsophon 及 SOPHON FFmpeg／OpenCV 开发包。若 `ldd` 列出 `not found`，检查缺失的库和搜索路径。若列表缺少 `h264_bm` 或 `hevc_bm`，检查当前使用的 FFmpeg 版本。[设备登录及 SDK 安装](../../docs/setup.md)

![bm-smi 双卡状态](../images/bm-smi-dual-card.png)

首次使用时，在当前账号可写的目录克隆仓库。已有源码或部署包时，直接进入仓库根目录，执行最后一行核对随仓素材。后续命令默认从板端仓库根目录执行。

```bash
git clone https://github.com/XingTunAI/bm1684x-ep-demos.git
cd bm1684x-ep-demos
sha256sum -c data/showcase/SHA256SUMS
```

本指南使用的麦金尼街景短片（`data/showcase/mckinney-2026.mp4`）随仓库提供。画面是美国得州麦金尼市中心街口的一辆红色车辆。视频为 H.264、1920×1080、24 FPS，共 190 帧，约 7.92 秒，无音轨。定时运行使用本地循环。模型单独准备；磁盘需容纳权重、构建产物和逐帧记录。[素材与许可](../../data/showcase/README.md)
