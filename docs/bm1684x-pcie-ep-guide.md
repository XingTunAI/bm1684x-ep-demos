# BM1684X PCIe EP 使用指南

## 目录

- [1　设备能做什么，怎样确认本机配置](#section-1)
- [2　用 EP Demo 看检测画面](#section-2)
- [3　接入自己的算法](#section-3)

<a id="section-1"></a>

## 1　设备能做什么，怎样确认本机配置

BM1684X 作为 PCIe 端点（EP），由主控分配视频解码、图像处理和模型推理任务。主控可以是 RK3588，也可以是配有相应接口和驱动的其他平台。

按主板与卡型选用 BTB（板对板）或支持 PCIe 的 M.2 接口。一拖二、一拖四分别表示一台主机带两张、四张卡。下文以 RK3588 Linux + 两张 BTB 卡为例。

### 驱动是否加载并绑定到每张卡？

先确认机型和固件版本，对照设备厂商的配套清单核对主控内核、PCIe 驱动和算能 SDK。板端运行库与编译用的开发包应来自该固件配套的软件版本。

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

按装卡数核对节点和读写权限。bm-smi --noloop 显示一次状态。

![bm-smi 双卡状态](images/bm-smi-dual-card.png)

图为 RK3588 双卡样机。两张 SM7 均为 PCIE、Active。选卡用 card 列编号；四卡设备按本机列出的四个编号核对。

### 推理运行库和样例依赖是否就绪？

```bash
command -v bmrt_test ffmpeg python3 g++
ldd "$(command -v bmrt_test)"
ffmpeg -hide_banner -decoders 2>&1 | grep h264_bm
```

应看到工具路径、libbmrt 和 libbmlib 的实际位置，以及 h264_bm 解码器。依赖显示 not found 时，先检查运行库及库搜索路径。



<a id="section-2"></a>

## 2　用 EP Demo 看检测画面

### 进入工程并选一段视频

以下 HDMI 和网页命令以 RK3588 双卡样机为例，在同一个 Bash 终端执行。样机已部署 EP Demo、YOLOv8s 和公路样片。其他主控请先核对适配该平台及内核的 PCIe 驱动、运行库和显示环境，按实际部署位置调整路径。

```bash
cd /userdata/1684X-EP-demo
VIDEO=data/inputs/street/highway_1080p25_h264_8mbps.mp4
ls -lh "$VIDEO" demos/hdmi_wall/build/hdmi_wall.pcie
```

首次部署的设备从 [bm1684x-ep-demos](https://github.com/XingTunAI/bm1684x-ep-demos) 获取源码。安装匹配的 SDK 后，执行以下步骤；已有部署可跳过。这里选用准备脚本下载的官方视频。

```bash
git clone https://github.com/XingTunAI/bm1684x-ep-demos.git
cd bm1684x-ep-demos
bash scripts/prepare.sh
bash demos/hdmi_wall/build.sh
VIDEO=third_party/sophon-demo/sample/YOLOv8_plus_det/datasets/test_car_person_1080P.mp4
```

### 模型或样片下载失败

若 dfss 提示 `cannot write meta file`，先检查当前用户对实际下载目录的写权限。默认情况下，EP 工程把模型包下载到 `third_party/sophon-demo/sample/YOLOv8_plus_det/models/`，类别表和官方视频下载到同一样例的 `datasets/`。在仓库根目录用运行下载的账号执行：

```bash
SAMPLE="$PWD/third_party/sophon-demo/sample/YOLOv8_plus_det"
id
ls -ld "$SAMPLE" "$SAMPLE/models" "$SAMPLE/datasets"
df -h "$SAMPLE"
df -i "$SAMPLE"
```

目录属于 root 且权限为 755 时，普通用户可以进入和读取，只有属主可以在其中新建文件。先核对报错文件的父目录；子目录尚未创建时，核对样例目录。可在当前用户可写的目录重新准备资源，或请管理员给该用户配置对应目录的写权限。中断后按文件检查模型、类别表和视频，单独补齐缺失项，再继续构建。[写入测试和分项重试命令](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/data/README.md#下载中断与完整性检查)

### 接了 HDMI：先看单卡一路

接好显示器，在板子的图形桌面打开终端。下例使用卡 0；若选另一张卡，将 --device 改成 bm-smi 显示的卡号。播放期间应看到样片连续更新，有目标时画面上出现检测框。

```bash
bash demos/hdmi_wall/run.sh --device 0 --streams 1 --model s \
  --input "$VIDEO" --duration 60
```

提前结束时，在同一仓库的另一个终端运行 bash demos/hdmi_wall/run.sh --stop。通过串口或 SSH 控制 HDMI 时，先按[显示环境说明](https://github.com/XingTunAI/bm1684x-ep-demos/blob/master/demos/hdmi_wall/docs/display.md)配置板端桌面会话。

### 没接显示器：用同网段浏览器看双卡

这台一拖二的预装版本支持 --web。先查板端 IP 和启动器选项。新拉取的版本若未列出 --web，请使用上面的 HDMI 入口。

```bash
hostname -I
bash demos/hdmi_wall/multi_run.sh --help | grep -- --web
```

在支持 --web 的设备上选择电脑能访问的板端 IPv4。以下以 192.168.5.190 为例，两张卡各跑一路。网页预览需要板端 Python 能加载 Pillow。

```bash
PYTHONPATH="$PWD/demos/hdmi_wall/build/web-python" \
bash demos/hdmi_wall/multi_run.sh --devices 0,1 --streams 1 \
  --model s --input "$VIDEO" --duration 120 --web 192.168.5.190:8080
```

演示运行期间，在同网段电脑打开 http://192.168.5.190:8080/，按卡号切换画面。两页都应持续更新，并显示各自的检测结果。需要提前结束时，在板端另一个终端运行 bash demos/hdmi_wall/multi_run.sh --stop。

<a id="section-3"></a>

## 3　接入自己的算法

看过整机效果后，若要把已有 SoC 工程搬到 PCIe 卡，进入独立的[算法迁移仓库](https://github.com/XingTunAI/bm1684x-soc-to-pcie)。先保存自己的模型、测试输入和 SoC 输出，再用相同输入核对 PCIe 结果。
