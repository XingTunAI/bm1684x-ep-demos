# 5　YOLOv8 带框录像和事件抓拍

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　命令在 RK3588 的仓库根目录执行。

先按[第 4 节](04-detection.md)编译 YOLOv8 并准备模型。以下两条运行命令都读取随仓街景。第一条将检测框写入 MP4，第二条在首次检出符合条件的 bus 时保存整帧和局部图。

```bash
video=data/showcase/mckinney-2026.mp4
bash demos/yolov8/run.sh --devices 0 --input "$video" \
  --mode encode --warmup 5 --duration 32
bash demos/yolov8/run.sh --devices 0 --input "$video" \
  --snapshot-class bus --warmup 3 --duration 15
```

![板端带框录像的麦金尼街景](../../data/showcase/mckinney-yolov8.jpg)

图为板端 `output.mp4` 的第 72 帧。左侧同一辆车出现 `bus` 和分数较低的 `train` 候选，可对照完整 JSON。录像使用置信度阈值 0.25、NMS 0.7、目标码率 4000 kbps。两轮正式 32 秒分别达到 8.43 和 4.59 检测 FPS；全程分别写出 300 和 167 条记录，成片回读帧数一致。文件按 24 FPS 播放，这两轮离实时录像仍有差距。

抓拍在每路首次命中指定类别且分数达到 0.5 时，用 VPP 和 JPU 保存 `snapshot.jpg` 与 `snapshot-roi.jpg`。板测第 0 帧命中 `bus`，整帧 1920×1080，ROI 为 292×234；正式 15.03 秒平均 23.76 FPS，服务 P95 为 58.79 ms，全程 422 帧。把 `bus` 改为 `zebra` 可观察未命中分支。录像同时加 `--output-codec hevc --snapshot-class bus`，另一轮正式 20 秒完成 4.34 FPS，HEVC 成片回读 98 帧，抓拍也通过核验。

打开各路输出目录，对照 `output.mp4` 和 `detections.jsonl` 检查录像帧数与框的位置。抓拍还应核对触发帧及裁剪区域。若文件缺失，先在卡级 `report.md` 和该流 `stderr.log` 查找错误，再核对磁盘空间与 `snapshot_frame`。[抓拍局部图](../../data/showcase/mckinney-bus-roi.jpg) · [录像及抓拍板测](../../demos/yolov8/README.md#带框录像与事件抓拍)
