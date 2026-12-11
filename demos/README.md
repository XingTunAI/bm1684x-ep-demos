# 应用与性能 Demo

从板端仓库根目录运行。各 Demo 的说明列出输入、模型、命令及输出位置。需要先确认单项功能是否可用，可运行[六个 SDK 样例](../examples/README.md)。

| 用途 | 入口 | 可以核对的结果 |
| --- | --- | --- |
| 视频解码 | [硬件解码](decode/README.md) | H.264、H.265 单卡 32 路测试的总 FPS 和逐路计数 |
| 视频编码 | [硬件编码](encode/README.md) | 单卡 12 路编码总 FPS、每路 MP4 及回读帧数 |
| 目标检测 | [YOLOv8](yolov8/README.md) | 逐帧检测框、带框录像和按类别抓拍 |
| 目标检测 | [YOLO26](yolo26/README.md) | 逐帧检测结果及同源帧的检测框对照 |
| 实时预览 | [视频墙](hdmi_wall/README.md) | 单卡或多卡的 HDMI、网页预览，以及多路展示和压测 |
| 文本问答 | [LLM](llm/README.md) | 问题、回答、首 token 延迟与生成速度 |
| 看图问答 | [VLM](vlm/README.md) | 输入图像、提示与模型回答 |
| 大小模型协作 | [单图触发](cascade/README.md) · [连续视频复核](cascade/VIDEO.md) | YOLO 命中事件、抓拍图及 LLM 摘要或 VLM 复核结果 |
