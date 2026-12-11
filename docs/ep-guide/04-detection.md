# 4　YOLOv8 与 YOLO26 逐帧检测

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　命令在 RK3588 的仓库根目录执行。

## YOLOv8s INT8，查看逐帧记录

输入为麦金尼街景短片 `mckinney-2026.mp4`（1080p24）。本例使用[第 2 节](02-sdk-checks.md)准备的 YOLOv8s INT8 B1、COCO 类别表及 SOPHON SDK。默认 `analysis` 只写检测记录，`device-bgr` 路径按源帧率循环读取。

```bash
bash demos/yolov8/build.sh
bash demos/yolov8/run.sh --devices 0 --streams 1 \
  --input data/showcase/mckinney-2026.mp4 --warmup 5 --duration 20
```

单卡单路实测 20.02 秒，平均检测 23.72 FPS，最慢窗口 23.57 FPS。服务时间 P95 为 57.66 ms，即约 95% 的帧在这一时间内完成服务。含预热共记录 588 帧。双卡复跑时使用相同街景，将参数改为 `--devices 0,1 --streams 2 --duration 60`。已有板测的四路记录均通过核验。[随仓逐帧记录及板测摘要](../../data/showcase/README.md)

## YOLO26s FP32，对照同一帧的检测框

复用官方 `sophon-demo` 源码，另下载 YOLO26 的模型和类别文件。默认 FP32 B1、BGR，帧宽须能被 64 整除。使用同一街景及卡 0。

```bash
Y26=third_party/sophon-demo/sample/YOLO26
bash "$Y26/scripts/download.sh" --BM1684X
bash demos/yolo26/build.sh
bash demos/yolo26/run.sh --devices 0 --streams 1 \
  --input data/showcase/mckinney-2026.mp4 --warmup 3 --duration 20
```

正式 20 秒解码和检测均为 480 帧，即 24.00 FPS，流水线 P95 为 33.36 ms，含预热有 552 条记录（运行 ID 末尾 `5f5d8b50e5a3`）。用同权重和 0.25 阈值对照第 0、72、144 帧，本实现为 18、14、8 框，官方 Python BMCV 为 16、13、8 框。三帧对照见 [逐框记录](../../data/showcase/yolo26-comparison.json)。

两个模型都可用 `--devices` 选卡，`--streams` 指定每张卡的路数，`--bmodel` 和 `--classnames` 指定模型和类别表。打开终端打印的结果目录，先在外层 `summary.json` 确认任务完成且各卡 `exit_code=0`，再查看卡级统计和逐帧 `detections.jsonl`。`class_id` 对应类别表，`score` 为置信度，`xyxy` 为框的两角坐标。空数组表示该帧未检出目标。[YOLOv8 参数](../../demos/yolov8/README.md) · [YOLO26 参数](../../demos/yolo26/README.md)
