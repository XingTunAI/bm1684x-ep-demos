# 10　从日志定位问题，接入自己的算法

[返回指南目录](../bm1684x-pcie-ep-guide.md)

| 现象 | 优先核对 |
| --- | --- |
| 卡数、卡号或权限不符 | 对照厂商装卡清单、`lspci`、设备节点和 `bm-smi`，记录 PCIe 地址与运行账号。先复跑 `device_info` 和对应卡的 `memory`。 |
| 构建失败或启动缺库 | 查看首条 CMake 或链接报错；核对运行库和开发包版本、`ldd` 输出与 SDK 搜索路径。 |
| 解码停滞或 FPS 异常 | 核对 H.264/H.265 与源帧率、1080p 输入和硬件解码器；查该流 `stderr.log`、`progress.log` 和实际窗口。 |
| 检测有结果，画面无框或坐标不符 | 对照同一源帧、模型与 COCO 类别表，核对原图坐标及置信度，再查卡级日志与启动参数。 |
| 网页打不开或 HDMI 黑屏 | 查 `viewer.log`、绑定地址、端口、Pillow 和每卡 worker 日志；HDMI 核对 `ffplay`、`DISPLAY` 和桌面认证。 |
| 卡上模型加载或生成失败 | 检查单芯权重、BM1684X 目标、可用卡号、设备内存、tokenizer／processor，读取 `answer.json` 或 `event.json` 及 `review.log`。 |

提交问题时附上本次运行目录、命令、卡号、SDK 版本、模型名、输入文件或其校验值，以及首条报错。视频问题还应写明预热时长、正式测量时长和处理策略，并分别列出各路的解码与检测帧数。

迁移已有 SoC 工程时，先保存模型、输入和原设备的输出。在主控上编译并完成单卡运行，用同一输入核对结果，再扩展到多张卡。视频检测可参考本仓库的逐帧 JSON 和按卡启动命令。[SoC 到 PCIe 迁移仓库](https://github.com/depthgo/bm1684x-soc-to-pcie) · [EP 开发板验证清单](../../docs/demo-delivery-review.md)
