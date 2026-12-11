# RK3588 + BM1684X EP Demo

程序运行在 RK3588 上，通过 PCIe 选择一张 BM1684X 卡，调用视频编解码、图像处理和模型推理。第一次使用可以先看一幅检测画面，也可以从几行 C++ 学起。

![2026 年街景实拍，卡 0 的 YOLOv8 带框录像截图](data/showcase/mckinney-yolov8.jpg)

[下载 7.92 秒的街景样片与对照图](data/showcase/README.md) · [自己录制同一段带框视频或抓拍公交车](demos/yolov8/README.md#带框录像与事件抓拍)

## 第一次拿到设备

通过串口、ADB 或 SSH 登录 **RK3588 主控**，在板端运行 `bm-smi --noloop`，记下卡号。下面的示例使用卡 0。首次连接、取得源码和检查 SDK 的步骤见[环境准备](docs/setup.md#从电脑进入设备)。

| 我想先做什么 | 从哪里开始 | 成功时能看到什么 |
| --- | --- | --- |
| 接着 HDMI，看一路车辆和行人检测 | [单卡首次运行](demos/hdmi_wall/docs/single-device.md#首次运行) | 随仓街景持续播放，检测框跟随目标，终端给出结果目录 |
| 没接显示器，用电脑看同一路检测 | [浏览器预览](demos/hdmi_wall/README.md#无显示器运行) | 打开板端地址即可看卡 0 的画面。添加第二张卡后可切页 |
| 把 SDK 接进自己的 C++ 工程 | [枚举设备并读回 4 KiB](examples/README.md#从源码到第一次调用) | 显示卡号和芯片 ID，内存示例打印 `verified_bytes=4096` |

需要离线带走操作步骤时，可下载 [EP 使用指南 PDF](docs/bm1684x-pcie-ep-guide.pdf)。首次接触算能平台，可先读[主控、加速卡与 SDK 的分工](docs/sophon-basics.md)。

## 跑通以后学什么

| 下一步 | 用哪个示例 | 观察什么 |
| --- | --- | --- |
| 拆开视频处理流程 | [六个 SDK 示例](examples/README.md) | 读对应的 `main.cpp`，看主机与卡之间传了哪些数据、用什么结果校验 |
| 只测硬件解码 | [解码 Demo](demos/decode/README.md#首次运行) | 在逐路报告里看解码帧数与速度，无需准备模型 |
| 生成可播放的视频 | [H.264 / H.265 编码](examples/video/README.md) | 写出 MP4，重新解码并核对 25 帧 |
| 保存每帧检测框供程序读取 | [独立 YOLOv8](demos/yolov8/README.md) | 用官方 1080p24 样片，读取 `detections.jsonl` 中的类别、置信度和原图坐标 |
| 试用另一种检测模型 | [YOLO26](demos/yolo26/README.md) | FP32 单卡板测，固定帧与官方实现逐框对照 |
| 输入文字，生成回答 | [LLM 文本问答](demos/llm/README.md) | Qwen2.5-1.5B 单卡示例，原生 C++ 已上板生成回答；提供 Python 配置 |
| 针对一张图提问 | [VLM 单图问答](demos/vlm/README.md) | Qwen2.5-VL-3B 单卡示例，街景与远山两张图已得到不同中文回答 |
| 让大小模型配合处理同一事件 | [YOLO 检测 → LLM 摘要或 VLM 看图复核](demos/cascade/README.md) | 已验证同卡并发、双卡分工以及命中后生成文本摘要；同卡和分卡 VLM 看图复核均已运行 |
| 扩展到多卡、多路 | [多设备视频墙](demos/hdmi_wall/docs/multi-device.md) · [路数与实测画面](demos/hdmi_wall/docs/layouts.md) | 逐卡、逐路看检测和预览速度。已有三卡各 32 路的五分钟记录，四卡待实测 |
| 迁移已有 SoC 算法 | [SoC 到 PCIe 迁移指南](https://github.com/depthgo/bm1684x-soc-to-pcie) | 用同一模型和输入对照迁移前后的输出 |

性能数据、故障排查和历次板测可按问题查阅[文档导航](docs/README.md)。
