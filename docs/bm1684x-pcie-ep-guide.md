# BM1684X PCIe EP 使用指南

## 修订记录

| 日期 | 作者 | 版本 | 修改说明 |
| --- | --- | --- | --- |
| 2026-12-11 | PQ Qiu | V1.0.0 | 初始版本，说明设备检查、HDMI 单路演示和网页双卡演示。 |

## 目录

- [1　设备能做什么，怎样确认本机配置](#section-1)
- [2　用 EP Demo 看检测画面](#section-2)
- [3　接入自己的算法](#section-3)

<a id="section-1"></a>

## 1　设备能做什么，怎样确认本机配置

### 首次使用前，向设备厂商确认硬件资源

请按整机型号和硬件版本，向设备厂商取得这台设备的出厂配置清单，确认以下三项，再上机检查。

- **主控与外设**　确认主控型号、内存容量，以及本机可用于演示的 HDMI 输出口或网口。
- **算力卡**　确认 BM1684X 卡的型号、实装数量和每张卡的板载内存容量。一拖二、一拖四分别表示一台主控连接两张、四张卡。
- **卡与主控的连接**　确认哪些 BTB（板对板）位置已装卡，以及每个位置连接的 PCIe 通道数和支持的链路速率。

下文以 RK3588 一拖二设备为例。运行视频检测时，主控按卡号分配任务。BM1684X 负责视频解码、图像处理和模型推理，主控读取结果用于显示。

### 驱动是否加载并绑定到每张卡？

请设备厂商提供与该硬件版本配套的固件及软件版本清单，按清单核对主控内核、PCIe 驱动、算能运行库和编译用的开发包。 RK3588 示例使用的软件包见[环境准备说明](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/docs/setup.md#sdk-和构建工具)。

```bash
lsmod | grep -w bmsophon
lspci -nnk -d 1f1c:1686
```

第一条应显示内核模块 bmsophon。Used by 一列显示 0 也可以是正常的。第二条按 PCIe 地址列出 BM1684X，每张卡应显示 Kernel driver in use: bmdrv。

### 当前账号能看到哪些设备？

```bash
ls -l /dev/bm-sophon[0-9]*
bm-smi --noloop
```

将厂商清单上的实装卡数与 lspci 枚举的卡数、设备节点数及 bm-smi 列出的卡数逐项核对，再检查当前账号对节点的读写权限。数量不一致时，记录 PCIe 地址和命令输出，请厂商按装卡位置核查后再运行演示。

![bm-smi 双卡状态](images/bm-smi-dual-card.png)

图中两张 SM7 的模式均为 PCIE，状态均为 Active。运行演示时，按本机 bm-smi 输出的 card 编号选卡。

### 推理运行库和样例依赖是否就绪？

```bash
command -v bmrt_test ffmpeg python3 g++
ldd "$(command -v bmrt_test)"
ffmpeg -hide_banner -decoders 2>&1 | grep h264_bm
```

应看到工具路径、libbmrt 和 libbmlib 的实际位置，以及 h264_bm 解码器。依赖显示 not found 时，先检查运行库及库搜索路径。



<a id="section-2"></a>

## 2　用 EP Demo 看检测画面

### 获取 EP Demo

完成第 1 节的环境检查后，在主控的 Linux 终端打开一个当前用户可写的目录，执行以下命令。已克隆仓库的设备可直接进入已有仓库的根目录。

```bash
git clone https://github.com/XingTunAI/bm1684x-ep-demos.git
cd bm1684x-ep-demos
```

### 第一次运行选哪个 Demo？

建议先跑 YOLOv8s 视频检测。下文以 RK3588 双卡设备为例，使用同一段官方视频。有 HDMI 显示器时，先用一张卡看一路检测画面。通过局域网查看时，可用浏览器分别看两张卡的结果。视频持续播放，车辆或行人经过时检测框随画面更新，即可确认这条演示流程已跑通。

在仓库根目录执行以下命令。准备脚本获取模型、类别文件和测试视频，编译脚本生成播放检测画面所需的程序。后续命令在同一个 Bash 终端执行。

```bash
bash scripts/prepare.sh
bash demos/hdmi_wall/build.sh
VIDEO=third_party/sophon-demo/sample/YOLOv8_plus_det/datasets/test_car_person_1080P.mp4
```

<!-- pagebreak -->

### 接了 HDMI：先看单卡一路

HDMI 演示需要主控的图形桌面和系统播放器。接好显示器，在能访问板端桌面的终端执行 `test -x /usr/bin/ffplay && echo 'ffplay OK'`，看到 `ffplay OK` 后启动演示。下例使用卡 0；若选另一张卡，将 --device 改成 bm-smi 显示的卡号。播放期间应看到样片连续更新，有目标时画面上出现检测框。

```bash
bash demos/hdmi_wall/run.sh --device 0 --streams 1 --model s \
  --input "$VIDEO" --duration 60
```

提前结束时，在同一仓库的另一个终端运行 bash demos/hdmi_wall/run.sh --stop。通过串口或 SSH 控制 HDMI 时，先按[显示环境说明](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/demos/hdmi_wall/docs/display.md)配置板端桌面会话。

### 没接显示器：用同网段浏览器看双卡

先查板端 IP，并确认本机部署的启动器支持 --web。若帮助信息中没有该选项，请使用上面的 HDMI 入口。

```bash
hostname -I
bash demos/hdmi_wall/multi_run.sh --help | grep -- --web
```

在支持 --web 的设备上选择电脑能访问的板端 IPv4。以下以 192.168.5.190 为例，两张卡各跑一路。网页预览需要板端 Python 能加载 Pillow。可用 `python3 -c "from PIL import Image"` 检查。若提示缺少 PIL，请按[网页预览说明](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/demos/hdmi_wall/README.md#无显示器运行)准备依赖。

```bash
bash demos/hdmi_wall/multi_run.sh --devices 0,1 --streams 1 \
  --model s --input "$VIDEO" --duration 120 --web 192.168.5.190:8080
```

演示运行期间，在同网段电脑打开 http://192.168.5.190:8080/，按卡号切换画面。两页都应持续更新，并显示各自的检测结果。需要提前结束时，在板端另一个终端运行 bash demos/hdmi_wall/multi_run.sh --stop。

### 看过检测画面后，还可以试什么？

| 想验证的能力 | 从哪里开始 | 看什么结果 |
| --- | --- | --- |
| 主控能否调用指定的卡 | [基础 SDK 示例](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/examples/README.md) | 枚举设备，并在指定卡上上传、读回和核对 4096 字节。 |
| 单独验证视频硬解码 | [解码 Demo](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/demos/decode/README.md) | 查看每路解码帧数和速度，无需加载检测模型。 |
| 在多张卡上运行目标检测 | [YOLOv8 检测](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/demos/yolov8/README.md) | 查看各卡分配的视频流和检测结果。 |
| 增加每卡视频路数 | [多卡视频墙](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/demos/hdmi_wall/docs/multi-device.md) | 对照各卡的画面和每路检测速度。 |

<a id="section-3"></a>

## 3　接入自己的算法

看过整机效果后，若要把已有 SoC 工程搬到 PCIe 卡，进入独立的[算法迁移仓库](https://github.com/XingTunAI/bm1684x-soc-to-pcie)。先保存自己的模型、测试输入和 SoC 输出，再用相同输入核对 PCIe 结果。
