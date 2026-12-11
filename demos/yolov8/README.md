# YOLOv8 单卡与多卡检测

[仓库首页](../../README.md) / [文档索引](../../docs/README.md)

用同一入口选择设备、每卡路数和运行时长。每张卡启动独立后端进程，每路完成硬件解码、预处理、YOLOv8 推理与检测记录写出。

## 第一次运行

在 RK3588 上确认[驱动与 SDK](../../docs/setup.md)和卡号后，从仓库根目录执行。下面用卡 0 处理[麦金尼街景短片 mckinney-2026.mp4](../../data/showcase/mckinney-2026.mp4)，正式测量 20 秒。

```bash
bash scripts/prepare.sh --showcase
bash demos/yolov8/build.sh
bash demos/yolov8/run.sh --devices 0 --input data/showcase/mckinney-2026.mp4 --duration 20
```

视频已随源码提供。`prepare.sh --showcase` 校验随仓素材，准备所需的算能源码、YOLOv8s INT8 模型和类别表。输入为 H.264、1920×1080、24 FPS。

运行结束后打开终端 `Results:` 后面的目录。先看 `summary.json` 的 `status` 是否为 `completed`、卡 0 的 `exit_code` 是否为 0，再打开卡内的 `stream_00/detections.jsonl` 看逐帧结果。每帧有一条记录，有目标时可看到类别、分数和框坐标。若失败，先读同目录的 `device_0.log`。

## 依赖与数据

| 资源 | 默认值或要求 |
| --- | --- |
| 自有输入 | 本地 H.264、1920×1080，需能读出有效帧率。用 `--input` 指定文件 |
| 官方资源 | [YOLOv8 样例目录与下载说明](../../data/README.md#官方资源)，模型在 `models/BM1684X/`，视频和类别在 `datasets/` |
| 替换模型 | 用 `--bmodel` 和 `--classnames` 指定配套模型与类别。可用 `bash scripts/prepare_yolov8n.sh` 准备 YOLOv8n |
| 构建产物 | `demos/yolov8/build/pipeline_worker.pcie`。启动器查找默认 `build/` 目录 |

## 运行

卡 0、1 均已枚举时，以下命令让每张卡各运行两路。若只有一张卡，把设备列表改为 `0`。

```bash
bash demos/yolov8/run.sh --devices 0,1 --streams 2 --duration 60 --input data/showcase/mckinney-2026.mp4
```

也可用 `python3 demos/yolov8/run.py`。相对路径以仓库根目录为基准。

| 参数 | 含义与默认值 |
|---|---|
| `--devices` | 不重复的设备编号列表，范围 0–3；默认 `0`，例如 `0,1` 或 `0,1,2,3`。设备须实际存在 |
| `--streams` | 每卡独立路数，1–32，默认 1；每路分别打开同一输入文件 |
| `--duration` | 每卡后端测量窗口秒数，正数，默认 60 |
| `--warmup` | 预热秒数，非负数，默认 5 |
| `--input` | 本地 1080p H.264，按文件实际帧率读取。省略时使用算能示例文件 `test_car_person_1080P.mp4` |
| `--bmodel / --classnames` | 覆盖默认模型和类别文件 |
| `--output` | 结果父目录，默认 `data/results/yolov8`；每次自动创建唯一子目录 |
| `--dry-run` | 打印命令计划；不检查文件、创建目录或启动硬件进程 |
| `--mode / --snapshot-class` | 选择 analysis 或 encode；录像通过 `--output-codec h264` 或 `hevc` 指定格式；可加一个 COCO 类别以保存一次抓拍 |
| `--help` | 查看完整入口参数 |

主入口默认使用 `analysis` 和 `device-bgr` 路径，按顺序处理帧、循环本地文件，不输出视频。通过 `--dry-run` 可检查实际后端命令。

YOLOv8 的预热从 worker 启动时开始，初始化可能占用预热，过长时也可能进入测量窗口。各卡独立开始，`--duration` 不等于启动器总运行时间。Ctrl+C 或某张卡失败会触发本次运行所属子进程的清理。

## 输出文件与字段

```text
data/results/yolov8/<run-id>/
  run.json                         # 命令、路径、计时配置、各卡状态
  summary.json                     # 外层进程退出与清理结果
  device_<id>.log                   # 对应后端的标准输出和错误
  device_<id>/<backend-run-id>/
    report.md
    config.json
    summary.json                   # 此卡的测量结果和输出核验
    run_state.json
    stages.csv
    streams.csv
    windows.csv
    step_<N>/
      summary.json
      samples.csv
      monitor.jsonl
      stream_<id>/
        detections.jsonl
        worker_summary.json
        progress.log
        stderr.log
```

`<run-id>` 使用 UTC 时间与随机标识；YOLOv8 后端另创建时间与进程号组成的 `<backend-run-id>`。外层 `summary.json` 的 `status`、`cards[].status`、`exit_code` 表示进程结果，不计算多卡总 FPS。查看每张卡后端目录下的报告、汇总及逐路 CSV 获取检测速率；不同卡的测量区间不保证重合。

`detections.jsonl` 每行对应一帧，`frame` 从零递增；即使没有目标，也写入空检测列表。`detections` 中每项包含 `class_id`、`score` 和原图像素坐标 `xyxy=[x1,y1,x2,y2]`。类别索引使用对应名称文件解释。

记录中的 `decode_ms`、`image_bridge_ms`、`preprocess_ms`、`inference_ms`、`postprocess_ms` 是阶段耗时；`schedule_lateness_ms` 是相对本地读取计划的落后时间。`worker_summary.json` 保存处理帧数及缓冲信息，卡级汇总核验记录连续性。

正常进程完成返回 0；运行失败返回 1；参数或启动前检查失败返回 2；保护超时返回 124；Ctrl+C 返回 130，SIGTERM 返回 143。保护超时为每卡 `duration + warmup + 600 + 120` 秒，只用于异常保护。

## 实际运行数据

以下为 2026-09-07 在 RK3588 + 单张 BM1684X 上留下的后端实测记录。输入为同一份本地 H.264、1920×1080、25 FPS 视频，各路独立读取；YOLOv8s INT8 batch 1，`analysis`、`device-bgr`，不编码视频。

| 路数 | 预热 | 实际测量时长 | 检测完成总 FPS | 记录状态 |
|---:|---:|---:|---:|---|
| 4 | 30 秒 | 60.14 秒 | 100.01 | `measured`，4 路记录连续且进程正常退出 |

总 FPS 使用正式窗口内的 6,014 帧除以 60.1351 秒计算，不能把含预热的全部 JSON 行数用于这一计算。100.01 是四路合计，不能据此判断每路每个窗口都达到 25 FPS。记录完整也不代表检测准确率已经验收。

2026-12-11 在 RK3588 双卡开发板用算能提供的 `test_car_person_1080P.mp4` 做过历史对照。卡 0 单路运行 60 秒，逐帧核验通过，共写出 1555 条记录（含预热）。双卡各两路运行 60 秒，四路记录均通过核验，两张卡的进程退出码均为 0。板测配置与结果标识见[交付检查记录](../../docs/demo-delivery-review.md)。

## 可选回传优化

YOLOv8 入口现在复用 HDMI 的检测器实现，保留独立的运行、记录和可选编码流程。默认仍完整读取输出；可显式启用已有 ReduceMax 辅助模型、稀疏候选后处理和相邻读取合并：

```bash
bash demos/yolov8/run.sh --devices 1 --streams 8 --duration 60 \
  --input data/inputs/highway_1080p25.mp4 --classnames data/models/coco.names \
  --output-buffer reuse --score-gate on \
  --score-gate-model data/models/score_gate/score_gate_reducemax_f32.bmodel \
  --gate-merge-budget-kib 64
```

辅助模型必须已经存在并匹配静态 FP32 `[1,8400,84]` 输出契约，不能用于任意 YOLO 模型。合并预算是允许多读的间隙字节，减少零散 SDK 调用，保留通过阈值的全部候选及多标签 NMS 语义；必要时回退完整读取。`reuse` 复用输出缓冲，检测器同时复用预处理缓冲。逐帧记录包含 gate 状态、读取字节数和候选行调用数。

通过 `--score-gate off` 可对照完整读取。先核对同一输入源帧的检测结果，再比较 FPS；不能把换模型或抽帧的差异当成等价加速。模型与辅助文件不随 Git 分发。

## 带框录像与事件抓拍

从新克隆的仓库执行 `bash scripts/prepare.sh --showcase` 和 `bash demos/yolov8/build.sh`。用同一段[近期街景](../../data/showcase/README.md)选一种输出，从仓库根目录执行。

```bash
video=data/showcase/mckinney-2026.mp4
bash demos/yolov8/run.sh --devices 0 --input "$video" --mode encode --warmup 5 --duration 32
bash demos/yolov8/run.sh --devices 0 --input "$video" --snapshot-class bus --warmup 3 --duration 15
```

![带框录像第 72 帧](../../data/showcase/mckinney-yolov8.jpg)

`--mode encode` 在每个 `stream_00/` 等流目录保存带框 `output.mp4` 和逐帧 JSON。标签背景随类别变化；相邻标签过密时保留检测框，完整分数以 JSON 为准。显示路径在主机 BGR 图上绘制，然后提交给板端编码器。进程退出后会读回 MP4，核对帧数、编码、尺寸和平均播放帧率。播放帧率与目标帧率的允许偏差为 0.05 FPS。正式窗口内每秒实际完成的推理帧数见报告的平均 FPS。

`--snapshot-class bus` 在每路首次出现置信度 ≥0.5 的公交车时，选该帧得分最高的匹配框，用卡上的 VPP 和 JPU 保存 `snapshot.jpg` 原始整帧及 `snapshot-roi.jpg` 局部。触发帧的 JSON 记录原框、偶数对齐后的实际裁剪框、文件名和耗时。两种输出可以在同一条命令中使用。把类别改为 `zebra` 可复跑未命中分支，报告中 `snapshot_frame` 为空。

### 连续事件抓拍

从仓库根目录运行。下面的命令在卡 0 检测公交车，预热 2 秒，正式测量 30 秒。检测和抓拍从 worker 开始运行时生效，预热期也可能产生第一个事件。

```bash
bash demos/yolov8/run.sh --devices 0 --streams 1 --mode analysis \
  --input data/showcase/mckinney-2026.mp4 --snapshot-class bus \
  --event-interval 3 --warmup 2 --duration 30
```

每路首次命中后，至少间隔 3 秒才允许下一次抓拍。间隔以板端单调时钟计算；同一帧多个合格框只保留得分最高的一个。一次持续出现的目标可以在后续间隔再次产生事件。这适合定时复核；统计独立车辆还需要跨帧跟踪。

每条流的 `stream_00/events/frame-000000000000.json` 以累计帧号命名，发布时，同目录的整帧和 ROI JPEG 已经写完。读取 JSON 的 `image`、`roi` 获取相对文件名，`score`、`box_xyxy`、`roi_xywh` 分别给出置信度、原框和实际裁剪区域。`frame` 跨循环累计，`source_frame` 是本轮本地文件里的帧号，`captured_monotonic_s` 是检测完成时的板端单调时钟。进程结束后，`worker_summary.json` 的 `event_count` 应与已发布的 JSON 数量相同；零命中时为 0。保留了原有首次抓拍文件和逐帧结果。未指定 `--event-interval` 时仍只做首次抓拍。

![第 0 帧的公交车抓拍](../../data/showcase/mckinney-bus-roi.jpg)

| 2026-12-11 开发板实测 | 工作量与结果 |
| --- | --- |
| 仅逐帧检测 | 卡 0、一路，设备 BGR、YOLOv8s INT8 B1，预热 5 秒、正式 20.02 秒，平均 23.72 FPS，最慢窗口 23.57 FPS；服务 P95 57.66 ms，全程 588 条记录 |
| 带框录像 | 单卡一路，YOLOv8s INT8 B1，1080p24，置信度 0.25、NMS 0.7，目标码率 4000 kbps。两轮各预热 5 秒、测 32 秒，正式窗口 8.43 和 4.59 FPS。含预热分别输出 300 和 167 条检测记录，MP4 均读回相同帧数。32 秒是板端测量时长，成片按 24 FPS 播放；该配置未达到实时录像 |
| H.265 录像加公交抓拍 | 同一模型和视频，`--mode encode --output-codec hevc --snapshot-class bus`，预热 3 秒、正式 20.03 秒，完成 4.34 FPS。全程 98 条检测记录，成品读回 98 帧 HEVC、1920×1080、24 FPS；第 0 帧两张 JPEG 的尺寸和解码均通过核验 |
| 事件抓拍 | 同模型、卡 0、默认分析路径，预热 3 秒、测 15.03 秒，实测 23.76 FPS、服务时间 P95 58.79 ms，全程 422 帧。第 0 帧命中 bus，原图 1920×1080，ROI 为 292×234；另跑 zebra 6 秒无抓拍 |
| 输出定位 | 录像运行 ID 末尾为 `b0bc9f5b0678`、`c93032c7b779`，抓拍为 `2e405c304a76`。结果目录有 `report.md`、每路 JSON 及输出文件。短测含本地文件循环 |

需要在命中后生成中文摘要，或让视觉语言模型看原图，可将整帧抓拍作为[大小模型协作示例](../cascade/README.md)的输入。
