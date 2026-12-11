# 附录　Demo 与 SDK 样例索引

[返回指南目录](../bm1684x-pcie-ep-guide.md)

要确认设备读写、图像处理或模型推理能否正常工作，可运行对应的 SDK 样例。要运行整段视频检测、使用大模型或验证多路性能，可从下表选择 Demo。

## 应用与性能 Demo

| 模块与正文位置 | 可以运行的示例 |
| --- | --- |
| [独立解码](../../demos/decode/README.md)（[第 3 节](03-codec-capacity.md)） | H.264／H.265 单路检查和单卡 32 路容量测试。 |
| [独立编码](../../demos/encode/README.md)（[第 3 节](03-codec-capacity.md)） | 单卡 12 路 H.264／H.265 编码、总吞吐和成品回读。 |
| [YOLOv8](../../demos/yolov8/README.md)（第 4、5 节） | 单卡或多卡逐帧检测、带框录像、按类别抓拍。 |
| [YOLO26](../../demos/yolo26/README.md)（[第 4 节](04-detection.md)） | 单卡或多卡检测，按相同源帧对照检测框。 |
| [视频墙](../../demos/hdmi_wall/README.md)（[第 6 节](06-live-preview.md)） | HDMI 或网页预览。多卡扩展见[展示与固定负载压测](../../demos/hdmi_wall/docs/showcase.md)、[解码与推理观测](../../demos/hdmi_wall/docs/decoder-observation.md)。 |
| [LLM 文本问答](../../demos/llm/README.md)（[第 7 节](07-text-generation.md)） | 正文使用 C++ 运行 Qwen。Python SAIL 交互入口可在同一会话继续追问，需另行准备环境。 |
| [VLM 看图问答](../../demos/vlm/README.md)（[第 8 节](08-visual-qa.md)） | 使用两张随仓实拍图分别提问，对照模型回答。 |
| [大小模型协作](../../demos/cascade/README.md)（[第 9 节](09-model-collaboration.md)） | 除单图触发外，还可运行[连续视频事件复核](../../demos/cascade/VIDEO.md)。YOLO 持续检测，命中后由 VLM 查看裁剪图，或由 LLM 根据检测结果生成摘要。 |

## 六个 C++ 基础样例

[基础 SDK 示例](../../examples/README.md)覆盖设备枚举、内存读写、图像裁剪与缩放、JPEG 编解码、模型推理和视频转码。前五项的命令见[第 2 节](02-sdk-checks.md)。第六项用 `examples/build/video` 在选定卡上转码，重新打开输出 MP4 并核对帧数，见[C++ 转码与回读](../../examples/video/README.md)。没有外部素材时，可以用示例脚本生成 JPEG 和测试视频。

## 性能排查

[诊断工具](../../tools/diagnostics/README.md)提供 PCIe 上传与下载带宽、模型计算与输出回读耗时、不同 batch 的推理计时，以及 TPU 负载下的解码对照。各项使用条件与命令见对应工具说明。
