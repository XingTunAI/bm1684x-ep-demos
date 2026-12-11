# 9　YOLO 触发大模型与同卡并发

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　命令在 RK3588 的仓库根目录执行。

## 单张街景触发，按需要选择复核卡

输入为麦金尼街景第 72 帧（960×540 JPEG）。需要[第 2 节](02-sdk-checks.md)的 YOLOv8s 资源和单图检测工具。文字转述使用[第 7 节](07-text-generation.md)的 BMRuntime 环境，看图复核使用[第 8 节](08-visual-qa.md)的 VLM Python 环境。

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

## 两个进程同时使用一张卡

在板端打开两个终端，均进入仓库根目录。先在第一个终端启动下面的 YOLO 命令。预热完成后，在第二个终端运行[第 7 节](07-text-generation.md)的文本问答命令。使用 `--device 0` 测同卡并发，重复测试时用 `--device 1` 测双卡分工。保持提示词相同，记录问答用时、首 token 延迟及问答期间完成的检测帧数。

```bash
bash demos/yolov8/run.sh --devices 0 --streams 1 --duration 60 \
  --input data/showcase/mckinney-2026.mp4
```

历史对照使用算能另行提供的 `test_car_person_1080P.mp4`。该次板测中，两个模型同在卡 0 时，2.18 秒问答窗口完成 62 帧检测，首 token 0.284 秒，生成 26.90 token/s。分卡时 1.80 秒内完成 43 帧，首 token 0.249 秒，生成 32.92 token/s。短窗完成帧数可包含追赶处理。[并发原生命令与计时口径](../../demos/cascade/README.md)
