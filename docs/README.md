# 文档导航

[仓库首页](../README.md) · [EP 使用指南分章目录](bm1684x-pcie-ep-guide.md) · [历史调查与验证](archive/README.md)

第一次拿到板子，可从[单卡演示或 SDK 入门](../README.md#第一次拿到设备)选一条路径。此页用于按问题查资料。

## 准备与运行

| 目的 | 文档 |
|---|---|
| 连接设备、准备 SDK 与构建环境 | [环境准备](setup.md) |
| 在自己的 C++ 程序中选卡、传输数据、编解码或推理 | [基础调用与移植示例](../examples/README.md) |
| 没有显示器，通过浏览器看多卡检测结果 | [网络视频墙](../demos/hdmi_wall/README.md#无显示器运行) |
| 下载模型与素材、查找输出位置 | [数据与资源](../data/README.md) |
| 选择路数、看实际画面与流畅度 | [4 / 8 / 16 / 24 / 32 路效果](../demos/hdmi_wall/docs/layouts.md) |
| 运行多卡视频墙与当前优化配置 | [HDMI 入口](../demos/hdmi_wall/README.md)、[线性解码与素材](../demos/hdmi_wall/docs/linear-materials.md) |
| 核对单芯片 1080p25 标称能力 | [32 路解码与 12 路编码的测试命令](ep-guide/03-codec-capacity.md) |
| 把视频编码为可播放的 MP4 | [H.264 / H.265 编码与回读](../examples/video/README.md) |
| 确认生成式模型需要哪些资源 | [LLM 文本问答](../demos/llm/README.md) · [VLM 单图问答](../demos/vlm/README.md) |
| 同卡或分卡运行大小模型 | [按检测结果触发大模型](../demos/cascade/README.md) |
| 按用途选择应用与性能测试 | [应用与性能 Demo 目录](../demos/README.md) |
| 不出画面、设备或进程异常 | [显示排错](../demos/hdmi_wall/docs/display.md)、[多设备运行](../demos/hdmi_wall/docs/multi-device.md) |

## 理解结果与排查性能

| 目的 | 文档 |
|---|---|
| 理解路数、FPS、TPU 与测试范围 | [性能说明](performance-overview.md) |
| 看最新实测与历史差异 | [三卡五分钟测试](../demos/hdmi_wall/docs/three-card.md)、[数据总览](../demos/hdmi_wall/docs/current-data.md) |
| 选择诊断工具 | [常用诊断入口](../tools/diagnostics/README.md)、[历史实验脚本清单](../tools/diagnostics/legacy/README.md) |
| 理解线性输出＋额外缓冲解决的问题 | [VPP 根因报告](vpp-root-cause.md) |
| 追溯 PCIe 调查过程 | [调查阅读顺序](pcie-reading-guide.md)、[证据索引](vpp-evidence-index.md) |
| 查看参数和指标定义 | [命令参数](../demos/hdmi_wall/docs/parameters.md)、[屏幕指标](../demos/hdmi_wall/docs/wall-indicators.md)、[输出字段](metrics.md) |
| 核对公式与硬件规格 | [计算流程](performance-calculations.md)、[卡的参数说明](card-performance-explained.md) |

## 维护约定

开发和板测人员可查[交付检查记录](demo-delivery-review.md)与[后续优化计划](ep-optimization-plan.md)。

运行入口与模块测试放在对应 Demo；共享定义和跨模块调查放在 `docs/`。常用诊断入口与历史实验的用途分别在诊断 README 和脚本清单说明。

日常文档说明当前用法，阶段调查统一归档到 `docs/archive/` 或模块的 `docs/archive/`，实验脚本放在 `tools/diagnostics/legacy/`。

新增报告记录输入、模型、设备链路、关键配置、正式时长和逐路连续性，注明适用范围。历史结果保留原条件；当前推荐只在运行说明维护，其他页面用链接引用。修改后检查受影响测试、文档链接及 `git diff --check`。

SDK 的 7 个 deb 包在 `data/sdk/sophon-debs-0.5.1_LTS/` 纳入 Git 跟踪，温控修复见[驱动补丁说明](../patches/bmsophon/README.md)。模型、视频、完整日志与本地工作资料按 `.gitignore` 保存，忽略不代表可以删除。日期报告的忽略例外需逐项添加。历史脚本和证据清单保留路径，移动前检查导入、命令引用和校验清单；本地证据路径用代码文字表示，避免形成无法在线访问的下载链接。
