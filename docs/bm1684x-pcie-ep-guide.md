# BM1684X PCIe EP 使用指南

本指南面向以 RK3588 为主控、BM1684X 为 PCIe 端点的设备。程序在 RK3588 Linux 上运行，按设备编号选择算力卡。基础调用、视频解码和编码、目标检测、双卡网页展示以及大小模型协作均可分别复跑。

板测使用 RK3588 ARM64、两张 BM1684X（每卡 16 GiB DDR）、libsophon 0.5.1 和 SOPHON 媒体库 0.14.0。下文使用 2026-12-11 的开发板记录，性能数据对应指定输入、配置和测量区间。

## 修订记录

| 日期 | 作者 | 版本 | 修改说明 |
| --- | --- | --- | --- |
| 2026-12-11 | PQ Qiu | V1.0.0 | 初始设备检查与检测演示。 |
| 2026-12-11 | PQ Qiu | V1.1.0 | 加入随仓街景、完整复跑命令和板测结果。 |

## 目录

- [1　检查硬件、SDK 和样片](#section-1)
- [2　验证基础 SDK 调用](#section-2)
- [3　独立解码和编码回读](#section-3)
- [4　YOLOv8 与 YOLO26 逐帧检测](#section-4)
- [5　YOLOv8 带框录像和事件抓拍](#section-5)
- [6　双卡视频墙与三种策略对照](#section-6)
- [7　Qwen2.5 文本问答](#section-7)
- [8　Qwen2.5-VL 单图问答](#section-8)
- [9　YOLO 触发大模型与同卡并发](#section-9)
- [10　从日志定位问题，接入自己的算法](#section-10)

<!-- pagebreak -->

<a id="section-1"></a>

## 1　检查硬件、SDK 和样片

先向设备厂商取得对应硬件版本的装卡配置、BTB 位置与 PCIe 通道、显示与网络接口，以及内核、驱动和 SDK 清单。一拖二表示一台主控接两张卡。通过串口、ADB 或 SSH 登录 RK3588，以下 Bash 命令均在板端执行，文中标明电脑端的步骤除外。

```bash
lsmod | grep -w bmsophon
lspci -nnk -d 1f1c:1686
ls -l /dev/bm-sophon[0-9]*
bm-smi --noloop
command -v bmrt_test ffmpeg ffprobe cmake g++ python3
ldd "$(command -v bmrt_test)"
ffmpeg -hide_banner -decoders 2>&1 | grep -E 'h264_bm|hevc_bm'
```

核对 PCIe 枚举、设备节点和 bm-smi 的卡数。PCIe 列表中应显示驱动 bmdrv，运行账号应有设备节点读写权限。截图中的两张卡均为 PCIE、Active，命令里的卡号以本机为准。构建需要 CMake 3.13+、C++11、Python 3.9+、libsophon 和 SOPHON FFmpeg／OpenCV 的运行库及开发包。出现 `not found` 或缺少 `h264_bm` 时，先检查 SDK 和搜索路径。[设备登录及 SDK 安装](https://github.com/depthgo/bm1684x-ep-demos/blob/master/docs/setup.md)

![bm-smi 双卡状态](images/bm-smi-dual-card.png)

从可写目录克隆并进入仓库，已有仓库可直接进入根目录。首次克隆需有读取权限；客户部署包应包含此版的脚本和 `data/showcase/`。

```bash
git clone https://github.com/depthgo/bm1684x-ep-demos.git
cd bm1684x-ep-demos
sha256sum -c data/showcase/SHA256SUMS
```

随仓麦金尼街景为 H.264、1920×1080、24 FPS、190 帧、无音轨，约 7.92 秒。定时运行使用本地循环。模型单独准备；磁盘需容纳权重、构建产物和逐帧记录。[素材与许可](https://github.com/depthgo/bm1684x-ep-demos/blob/master/data/showcase/README.md)

<!-- pagebreak -->

<a id="section-2"></a>

## 2　验证基础 SDK 调用

### 枚举、PCIe 读写、VPP 和 JPU

在 EP 仓库根目录编译。枚举和 4 KiB PCIe 往返只依赖基础 SDK，VPP 和 JPU 由程序生成测试图；统一构建也需要 SOPHON 媒体开发包。以下用卡 0，在第一个命令成功后再执行各示例。

```bash
bash examples/build.sh
examples/build/device_info
examples/build/memory 0
examples/build/bmcv 0
examples/build/jpeg 0
```

| 示例 | 2026-12-11 单次板测结果 |
| --- | --- |
| device_info | `devices=2`，设备 0 和 1 的 `chip_id=0x1686`。 |
| memory | `device=0 verified_bytes=4096`，上传与读回逐字节一致。 |
| bmcv | VPP 将 128×128 ROI 缩放至 64×64，四条色带共 4096 个像素通过核验。 |
| jpeg | 256×256 合成图，质量 85，码流 1680 字节，读回测试块亮度为 48、192。 |

### 加载 bmodel 验证 TPU 推理

准备官方 YOLOv8s INT8 batch 1 权重。准备脚本还会下载官方仓库、类别文件和旧版对照样片；后续 YOLOv8 和视频墙复用同一模型及类别。

```bash
bash scripts/prepare.sh --showcase
Y8=third_party/sophon-demo/sample/YOLOv8_plus_det
MODEL="$Y8/models/BM1684X/yolov8s_int8_1b.bmodel"
examples/build/inference 0 "$MODEL"
```

板测输出网络 `yolov8s`，张量 `output0_Transpose_f32`，形状 `1×8400×84`。输入是全零缓冲，用于验证模型加载、调用和输出布局。换卡时改第一个参数；改用自己的 bmodel 时核对 BM1684X、单网络、单 stage、单输入和单输出。

编译缺头文件时检查 SDK 开发包，SDK 安装路径不同可查看 `examples/build.sh` 中的 `SOPHON_SDK`、`SOPHON_OPENCV`、`SOPHON_MEDIA`。枚举、内存往返或模型加载失败时，保留出错命令和终端输出，分别查设备节点权限、卡号或 bmodel 路径。[基础示例源码与核验值](https://github.com/depthgo/bm1684x-ep-demos/blob/master/examples/README.md)

<!-- pagebreak -->

<a id="section-3"></a>

## 3　独立解码和编码回读

### 只测一路硬件解码

输入为随仓 H.264 1080p24 视频。需要可用的卡 0、Python 3.9+ 和带 `h264_bm` 的 SOPHON FFmpeg，不用准备 bmodel。

```bash
bash demos/decode/run.sh --device 0 --steps 1 --codec h264 \
  --input data/showcase/mckinney-2026.mp4 \
  --target-fps 24 --min-fps 24 --warmup 3 --duration 20 \
  --window 5 --measure-only
```

`--steps 1` 表示一路。默认按源时间戳播放，`--target-fps` 应与源一致；`--measure-only` 只记录，`--throughput` 则用于本地不限速测试。换成 H.265 时用 `--codec hevc` 并检查 `hevc_bm`。

板测正式 20.023 秒，平均 24.27 解码 FPS，最慢窗口 24.16 FPS（运行 `20261211_150431_134960`）。进度采样边界会影响短窗口。运行结束后打开终端所指目录的 `report.md`、`streams.csv` 和 `summary.json`；遇到停滞或无帧先读 `step_1/stream_00/stderr.log`、`progress.log`。[解码参数与输出](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/decode/README.md)

### 编成 H.264 或 H.265，再核对成品

需要已构建的 `examples/build/video`（第 2 节），使用 SOPHON OpenCV／FFmpeg。卡 0 解码前 25 帧，同卡编码；每种编码使用各自的目录。

```bash
video=data/showcase/mckinney-2026.mp4
out=$(mktemp -d)
examples/build/video 0 "$video" h264 "$out/h264"
examples/build/video 0 "$video" hevc "$out/hevc"
for codec in h264 hevc; do
  ffprobe -v error -count_frames -select_streams v:0 \
    -show_entries stream=codec_name,width,height,nb_read_frames \
    "$out/$codec/clip.mp4"
done
```

两次均打印 `verified_frames=25`，输出 `clip.mp4`；回读均为 25 帧、1920×1080，编码分别为 h264 和 hevc，目标码率 2000 kbps。板测进程总时间分别为 5.421 和 5.364 秒，包含打开、编码和回读。若没有成片或帧数不符，先看终端中 `reader`、`writer` 或回读报错，并检查输出父目录权限和所用媒体库。[编码源码与回读步骤](https://github.com/depthgo/bm1684x-ep-demos/blob/master/examples/video/README.md)

<!-- pagebreak -->

<a id="section-4"></a>

## 4　YOLOv8 与 YOLO26 逐帧检测

### YOLOv8s INT8，先看逐帧记录

输入使用随仓 H.264 1080p24 视频，依赖第 2 节准备的 YOLOv8s INT8 B1、COCO 类别表及 SOPHON SDK。默认 `analysis` 只写检测记录，`device-bgr` 路径按源帧率循环读取。

```bash
bash demos/yolov8/build.sh
bash demos/yolov8/run.sh --devices 0 --streams 1 \
  --input data/showcase/mckinney-2026.mp4 --warmup 5 --duration 20
```

卡 0 单路短测，正式 20.02 秒平均完成 23.72 FPS，最慢窗口 23.57 FPS，服务时间 P95 为 57.66 ms；全程记录 588 帧（含预热，运行 ID 末尾 `f0c745481c01`）。另用官方样片完成双卡各两路、60 秒复测，四路记录通过核验，两张卡退出码均为 0。

### YOLO26s FP32，核对同源帧的框

复用官方 `sophon-demo` 源码，另下载 YOLO26 的模型和类别文件。默认 FP32 B1、BGR，帧宽须能被 64 整除。使用同一街景及卡 0。

```bash
Y26=third_party/sophon-demo/sample/YOLO26
bash "$Y26/scripts/download.sh" --BM1684X
bash demos/yolo26/build.sh
bash demos/yolo26/run.sh --devices 0 --streams 1 \
  --input data/showcase/mckinney-2026.mp4 --warmup 3 --duration 20
```

正式 20 秒解码和检测均为 480 帧，即 24.00 FPS，流水线 P95 为 33.36 ms，含预热有 552 条记录（运行 ID 末尾 `5f5d8b50e5a3`）。用同权重和 0.25 阈值对照第 0、72、144 帧，本实现为 18、14、8 框，官方 Python BMCV 为 16、13、8 框。三帧对照见 [逐框记录](https://github.com/depthgo/bm1684x-ep-demos/blob/master/data/showcase/yolo26-comparison.json)。

两个入口均支持 `--devices 0,1`、`--streams`（每卡路数）、`--bmodel` 和 `--classnames`。先查 `Results:` 下的外层 `summary.json`，确认 `completed` 与各卡 `exit_code=0`。再找卡级 `summary.json` 和 `detections.jsonl`，按类别表解释 `class_id`，用 `score` 和 `xyxy` 核对原图。空数组表示这一帧无目标。异常先查 `device_0.log`；框坐标异常先核对模型、类别与预处理契约。[YOLOv8 参数](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/yolov8/README.md) · [YOLO26 参数](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/yolo26/README.md)

<!-- pagebreak -->

<a id="section-5"></a>

## 5　YOLOv8 带框录像和事件抓拍

沿用第 4 节的构建产物和模型。前一条同时解码、检测并生成带框 MP4；后一条按 `bus` 触发一次抓拍。

```bash
video=data/showcase/mckinney-2026.mp4
bash demos/yolov8/run.sh --devices 0 --input "$video" \
  --mode encode --warmup 5 --duration 32
bash demos/yolov8/run.sh --devices 0 --input "$video" \
  --snapshot-class bus --warmup 3 --duration 15
```

![板端带框录像的麦金尼街景](../data/showcase/mckinney-yolov8.jpg)

图为板端 `output.mp4` 的第 72 帧。左侧同一辆车出现 `bus` 和分数较低的 `train` 候选，可对照完整 JSON。录像使用置信度阈值 0.25、NMS 0.7、目标码率 4000 kbps。两轮正式 32 秒分别达到 8.43 和 4.59 检测 FPS；全程分别写出 300 和 167 条记录，成片回读帧数一致。文件按 24 FPS 播放，这两轮离实时录像仍有差距。

抓拍在每路首次命中指定类别且分数达到 0.5 时，用 VPP 和 JPU 保存 `snapshot.jpg` 与 `snapshot-roi.jpg`。板测第 0 帧命中 `bus`，整帧 1920×1080，ROI 为 292×234；正式 15.03 秒平均 23.76 FPS，服务 P95 为 58.79 ms，全程 422 帧。把 `bus` 改为 `zebra` 可观察未命中分支。录像同时加 `--output-codec hevc --snapshot-class bus`，另一轮正式 20 秒完成 4.34 FPS，HEVC 成片回读 98 帧，抓拍也通过核验。

录像后在每路目录查 `output.mp4` 和 `detections.jsonl`，抓拍还应核对 JSON 中的触发帧及实际裁剪框。成片少帧或抓拍缺失时，先看卡级 `report.md` 和对应流的 `stderr.log`，再查磁盘空间和 `snapshot_frame`。[抓拍局部图](https://github.com/depthgo/bm1684x-ep-demos/blob/master/data/showcase/mckinney-bus-roi.jpg) · [录像及抓拍板测](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/yolov8/README.md#带框录像与事件抓拍)

<!-- pagebreak -->

<a id="section-6"></a>

## 6　双卡视频墙与三种策略对照

需要两张可用的卡、随仓街景、第 2 节的 YOLOv8s 模型和类别表，以及板端 Python Pillow。Pillow 导入失败时，使用 apt 的交付系统可安装 `python3-pil`，再执行检查。

```bash
python3 -c "from PIL import Image; print('Pillow OK')"
bash demos/hdmi_wall/build.sh
bash demos/hdmi_wall/multi_run.sh --devices 0,1 --streams 1 \
  --duration 25 --model s --policy all --infer-fps 0 \
  --input data/showcase/mckinney-2026.mp4 --web 127.0.0.1:18086
```

运行期间在**电脑终端**执行 `adb forward tcp:18086 tcp:18086`，浏览器打开 `http://127.0.0.1:18086/`，分别切换卡 0 和卡 1。也可在可信局域网用 `hostname -I` 查板端可达 IPv4，替换 `--web` 中的 `127.0.0.1`，浏览器使用同一 IP 和端口。

![卡 0 的网页实测画面](../data/showcase/mckinney-web.jpg)

图为卡 0 在 `latest`、5 FPS 限频组的网页预览。同一输入循环，YOLOv8s INT8 B1，双卡各一路；预热 3 秒、正式 25 秒、预览上限 10 FPS。三轮正式窗口内，两张卡均解码 600 帧（各 24.00 FPS），网页两页均读到至少三张不同的 JPEG。

| 策略及送检上限 | 卡 0 检测 FPS | 卡 1 检测 FPS | 正式窗口内完成帧数 |
| --- | ---: | ---: | --- |
| latest，5 FPS | 4.92 | 4.96 | 123 / 124 |
| latest，0（不限） | 23.28 | 23.56 | 582 / 589 |
| all，0（不限） | 23.96 | 23.96 | 各 599；全程各解码 672 帧、检测 672 帧 |

`all` 按顺序处理，实测策略丢帧为 0。`latest` 只保留最新待检帧，`--infer-fps 0` 取消送检限频；设为 `5` 可复跑限频组。预览帧率单独配置。运行 ID 末尾依次为 `c7a36808`、`efd131ed`、`4e2a1ce4`。

<!-- pagebreak -->

### 看统计、切到 HDMI 或加路数

画面 `DEC` 是解码 FPS，`INF` 是检测完成 FPS。比较策略时保持源、模型、卡号、路数、时长和预览设置相同。板端结果保存在 `data/results/hdmi-wall-multi/` 下，卡级 `summary.json` 用于查看正式窗口和全程计数。

网页服务启动后终端打印预览地址。打不开页面时先查绑定地址、ADB 转发或端口冲突，再读 `viewer.log`；卡页无画面时再读 `device_0/worker.log` 或相应卡的日志。可用浏览器访问 `http://127.0.0.1:18086/status.json` 查看预览状态。需要提前停止时，在板端另一个终端进同一仓库执行下面的命令。

```bash
bash demos/hdmi_wall/multi_run.sh --stop
```

接了物理 HDMI 时，在板端图形桌面终端执行下例。它依赖可执行的 `/usr/bin/ffplay`、正确的显示会话和访问权限。通过 SSH、ADB 或串口启动时，按固件的桌面会话配置 `DISPLAY` 与认证文件。此次三策略数据来自网页路径，物理 HDMI 按现场屏幕单独验收。

```bash
test -x /usr/bin/ffplay && echo 'ffplay OK'
printf 'DISPLAY=%s\n' "$DISPLAY"
bash demos/hdmi_wall/run.sh --device 0 --streams 1 --model s \
  --duration 25 --policy all --infer-fps 0 \
  --input data/showcase/mckinney-2026.mp4
```

单卡版可用 `bash demos/hdmi_wall/run.sh --stop` 停止。两卡各一路先验通后，可以尝试 `--streams 2`。每张卡会各自打开两路，切换网页只选择显示哪张卡。逐路观察 `DEC`、`INF` 和帧龄，特别是加路数后处理速度跟不上源时的积压。

[网页、调度和启动参数](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/hdmi_wall/README.md) · [HDMI 显示权限](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/hdmi_wall/docs/display.md) · [屏幕指标](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/hdmi_wall/docs/wall-indicators.md)

<!-- pagebreak -->

<a id="section-7"></a>

## 7　Qwen2.5 文本问答

此处复跑已板测的 ARM64 C++ BMRuntime 路径。输入一行中文，模型使用 BM1684X 单芯 Qwen2.5-1.5B INT4，512 token 上下文。需官方 `sample/Qwen` 源码、原生 tokenizer、BMRuntime 开发包和 `dfss`。复用第 2 节准备的官方源码；若缺 `dfss`，在用于下载的 Python 环境执行 `python3 -m pip install dfss`。

```bash
Q="$PWD/third_party/sophon-demo/sample/Qwen"
mkdir -p "$Q/models/BM1684X"
QMODEL=qwen2.5-1.5b_int4_seq512_1dev.bmodel
QURL=open@sophgo.com:sophon-demo/Qwen
(cd "$Q/models/BM1684X" && python3 -m dfss \
  --url="$QURL/qwen2.5/$QMODEL")
(
  set -e
  cd "$Q/cpp"
  python3 -m dfss --url="$QURL/cpp/third_party.zip"
  python3 -m zipfile -e third_party.zip .
  cmake -S qwen_bmlib -B qwen_bmlib/build -DTARGET_ARCH=pcie \
    -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_EXE_LINKER_FLAGS="-L$PWD/third_party/lib_soc"
  cmake --build qwen_bmlib/build -j2
)
```

`TARGET_ARCH=pcie` 选择 PCIe SDK；归档内的 `lib_soc` 提供 ARM64 tokenizer 静态库。确认得到 `cpp/qwen_bmlib/qwen_bmlib.pcie`，同时保留官方 `python/token_config/tokenizer.json`。

```bash
python3 demos/llm/run.py --device 0 \
  --question '用中文写四句话，介绍北京的春夏秋冬。'
```

板测卡 1 首 token 0.238 秒，后续 30.24 token/s，含加载的进程时间 5.80 秒。回答以“北京，四季如画”开头，实际写了两句。卡 0 同题首 token 0.210 秒、27.30 token/s。另一次卡 0 的 bm-smi 采样从 78 MB 升到 1394 MB，退出后为 78 MB；采样最高值受间隔影响。

结果位于 `data/results/llm/`。核对 `answer.json` 的 `status=reported`、实际回答和生成指标。更换卡号用 `--device`，超过短上下文时缩短提示。若提示缺权重、报告没有完整回答或超时，先检查模型、tokenizer、可执行文件权限，再查 `review.log`。[文本示例与原生构建说明](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/llm/README.md)

<!-- pagebreak -->

<a id="section-8"></a>

## 8　Qwen2.5-VL 单图问答

输入为两张 960×540 JPEG，权重为 BM1684X 单芯 Qwen2.5-VL-3B AWQ W4BF16、2048 token。需要第 2 节准备的官方源码中的 `sample/Qwen2_5-VL`、Python 依赖、`python/configs/` 处理器和匹配的 ARM64 PCIe SAIL。板测使用 Python 3.10 与原生构建的 SAIL 3.10.2。先在实际使用的环境检查 `EngineLLM` 和 `Bmcv`；已有可用环境直接下载权重。

```bash
python3 -c "from sophon import sail; print(sail.EngineLLM, sail.Bmcv)"
```

如果需要在 RK3588 原生构建，在仓库根目录执行。准备 Python 开发头文件、venv、CMake 与 SDK 开发包；已有对应源码时复用 checkout。软件包安装与模型下载需要网络。

```bash
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
git -c http.version=HTTP/1.1 clone --depth 1 -b v3.10.2 \
  https://github.com/sophgo/sophon-sail.git third_party/sophon-sail
bash demos/vlm/build_sail.sh third_party/sophon-sail
VLM="$PWD/third_party/sophon-demo/sample/Qwen2_5-VL"
grep -vi '^SILK2.Tools.logger' "$VLM/python/requirements.txt" \
  | python -m pip install -r /dev/stdin
python -m pip install dfss logbook
(
  set -e
  cd "$VLM/python"
  logger=silk2.tools.logger-1.0.2-py3-none-any.whl
  python -m dfss --url="open@sophgo.com:tools/silk2/$logger"
  python -m pip install "./$logger"
  python -m dfss --url=open@sophgo.com:sophon-demo/Qwen2_5_VL/configs.zip
  python -m zipfile -e configs.zip .
)
```

继续使用这套 Python 环境，在仓库根目录准备权重并复跑两图。默认问题为“请用一句中文描述这张图中最显眼的景物。”，视觉输入 `max_side=420`。

```bash
VLM="$PWD/third_party/sophon-demo/sample/Qwen2_5-VL"
m=qwen2.5-vl-3b-instruct-awq_w4bf16_seq2048_bm1684x_1dev_20250428_143625.bmodel
mkdir -p "$VLM/models/BM1684X"
(cd "$VLM/models/BM1684X" && python -m dfss --url="open@sophgo.com:sophon-demo/Qwen2_5_VL/$m")
python3 demos/vlm/run.py --device 0 \
  --image data/showcase/mckinney-frame72.jpg
python3 demos/vlm/run.py --device 0 \
  --image data/showcase/datong-2025.jpg
```

命令打印 `Results:`。检查 `answer.json` 为 `reviewed` 并保留 `review.log`。报错时先查当前 Python 的 SAIL 导入、`configs/` 和模型实际文件；上游脚本可能跳过已存在的目录。自定义位置可用 `--sample-dir`、`--model`。[VLM 依赖与配置来源](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/vlm/README.md)

<!-- pagebreak -->

### 两图同问的板端回答

两轮都在卡 0 独立加载同一权重。首 token 从模型程序处理问题开始，含视觉处理；进程全程还包含加载和退出。

![麦金尼街口原图](../data/showcase/mckinney-frame72.jpg)

**麦金尼街口**　“图中最显眼的景物是一辆红色的有轨电车。”首 token 3.382 秒，11.441 token/s，进程全程 28.55 秒。原图可核对红色车辆；“有轨”需结合其他证据。画面取自 Ranch9613 的 2026 年街景第 72 帧，CC0 1.0。

![大同俯瞰原图](../data/showcase/datong-2025.jpg)

**大同俯瞰**　“图中最显眼的景物是远处的山脉。”首 token 3.269 秒，12.262 token/s，进程全程 28.06 秒。截自 Liuxingy 的《平城 向南望永泰街》约 2.2 秒处并缩至 960×540。[大同原视频](https://commons.wikimedia.org/wiki/File:%E5%B9%B3%E5%9F%8E_%E5%90%91%E5%8D%97%E6%9C%9B%E6%B0%B8%E6%B3%B0%E8%A1%97.webm) · [衍生图许可 CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

另一次同卡先检测后看图时，bm-smi 记录到卡 0 用量由 78 MB 升至采样最高 4104 MB，退出后回到 78 MB。[原始回答及计时记录](https://github.com/depthgo/bm1684x-ep-demos/blob/master/data/showcase/board-results.json) · [原图与素材出处](https://github.com/depthgo/bm1684x-ep-demos/blob/master/data/showcase/README.md)

<!-- pagebreak -->

<a id="section-9"></a>

## 9　YOLO 触发大模型与同卡并发

### 单张街景触发，按需要选择复核卡

输入为麦金尼街景第 72 帧（960×540 JPEG）。需要第 2 节的 YOLOv8s 资源和单图检测工具。文字转述使用第 7 节的 BMRuntime 环境，看图复核使用第 8 节的 VLM Python 环境。

```bash
cmake -S tools/diagnostics -B tools/diagnostics/build \
  -DCMAKE_BUILD_TYPE=Release
cmake --build tools/diagnostics/build \
  --target detector_check.pcie -j2
img=data/showcase/mckinney-frame72.jpg
python3 demos/cascade/run.py "$img" --target bus --detect-only
python3 demos/cascade/run.py "$img" --target bus --review-device 1
python3 demos/cascade/run.py "$img" --target bus \
  --review-device 1 --reviewer vlm
```

默认用卡 0 检测，`--target` 取 COCO 类别名，`--min-score` 默认 0.5。只验证小模型可选 `--detect-only`，命中时为 `review_pending`；换成 `zebra` 可以检查 `no_match`。设置 `--review-device 0` 可让两个阶段依次使用卡 0。

卡 0 得到 1 个过阈值的 `bus` 框，分数 0.7842。LLM 接收检测类别、数量和最高分，卡 1 返回“检测器报告：类别为 bus，数量为 1，最高置信度为 0.78。”首 token 0.246 秒，30.70 token/s。VLM 读取原图，卡 1 复核及卡 0 同卡复核均描述红色有轨电车；首 token 分别为 3.009 和 3.442 秒，后续分别为 11.524 和 11.530 token/s。结合原图核对模型描述。

从 `data/results/cascade/` 进入本次目录。`detections.json` 的框为左上角和宽高；`event.json` 保留图像 SHA256、设备、命中记录和问题。文本成功为 `reported`，看图成功为 `reviewed`。若失败，先看 `event.json` 记录的阶段和错误，生成阶段再看 `review.log`。

### 两个进程同时使用一张卡

用两个板端终端，在第一个终端从仓库根目录启动 YOLO。预热后，在第二个终端运行第 7 节的文本命令并把 `--device` 改为 `0`。双卡对照时改回 `1`。用两轮相同提示，记录首 token、完成帧数和问答窗口。

```bash
bash demos/yolov8/run.sh --devices 0 --streams 1 --duration 60
```

用官方 1080p24 样片的单次并发板测，两个模型同在卡 0 时，2.18 秒问答窗口完成 62 帧检测，首 token 0.284 秒，生成 26.90 token/s。分卡时 1.80 秒内完成 43 帧，首 token 0.249 秒，生成 32.92 token/s。短窗完成帧数可包含追赶处理。[并发原生命令与计时口径](https://github.com/depthgo/bm1684x-ep-demos/blob/master/demos/cascade/README.md)

<!-- pagebreak -->

<a id="section-10"></a>

## 10　从日志定位问题，接入自己的算法

| 现象 | 优先核对 |
| --- | --- |
| 卡数、卡号或权限不符 | 对照厂商装卡清单、`lspci`、设备节点和 `bm-smi`，记录 PCIe 地址与运行账号。先复跑 `device_info` 和对应卡的 `memory`。 |
| 构建失败或启动缺库 | 查看首条 CMake 或链接报错；核对运行库和开发包版本、`ldd` 输出与 SDK 搜索路径。 |
| 解码停滞或 FPS 异常 | 核对 H.264/H.265 与源帧率、1080p 输入和硬件解码器；查该流 `stderr.log`、`progress.log` 和实际窗口。 |
| 检测有结果，画面无框或坐标不符 | 对照同一源帧、模型与 COCO 类别表，核对原图坐标及置信度，再查卡级日志与启动参数。 |
| 网页打不开或 HDMI 黑屏 | 查 `viewer.log`、绑定地址、端口、Pillow 和每卡 worker 日志；HDMI 核对 `ffplay`、`DISPLAY` 和桌面认证。 |
| 卡上模型加载或生成失败 | 检查单芯权重、BM1684X 目标、可用卡号、设备内存、tokenizer／processor，读取 `answer.json` 或 `event.json` 及 `review.log`。 |

给支持人员提供本次运行目录、输入或校验值、模型名称、卡号、执行命令、SDK 版本和第一条报错。视频问题同时记录预热、正式窗口、策略、逐路解码和检测帧数。将正式指标与含预热、收尾的全程计数分开。

已有 SoC 工程可从独立迁移仓库开始。保存原模型、输入和 SoC 基线输出；先在主控编译和跑通单卡，同一份输入核对 PCIe 输出，再扩展设备调度。视频检测可以参考 EP 逐帧 JSON 和卡级启动入口。[SoC 到 PCIe 迁移仓库](https://github.com/depthgo/bm1684x-soc-to-pcie) · [EP 开发板验证清单](https://github.com/depthgo/bm1684x-ep-demos/blob/master/docs/demo-delivery-review.md)
