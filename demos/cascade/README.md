# 让小模型筛选，再让大模型回答

给程序一张图，YOLOv8s 先产生候选框。命中指定类别和分数门槛时，主控把事件交给大模型；没有命中就结束。可以在一张卡上依次执行，也可以把检测和生成分给两张卡。以下示例用街景图中的公交车触发复核。

| 大模型接收什么 | 运行选项 | 输出可以怎样使用 |
| --- | --- | --- |
| YOLO 报出的类别、个数、最高置信度 | `--reviewer llm`（默认） | Qwen2.5-1.5B 将已有检测结果转述成一句话。以原始检测 JSON 核对数字 |
| 同一张原图和一个针对目标的问题 | `--reviewer vlm` | Qwen2.5-VL-3B 给出自己的画面描述。保留原图和两份输出，用于人工复核 |

要处理一段连续视频并在浏览器里逐条查看抓拍、复核回答和丢弃原因，可直接运行[连续视频跨卡事件复核](VIDEO.md)。

## 先验证小模型能触发事件

准备好[官方 YOLOv8s 模型和类别](../../data/README.md#官方资源)，在板端仓库根目录编译单图检测工具。这里复用仓库已有的 `detector_check.pcie`。

```bash
cmake -S tools/diagnostics -B tools/diagnostics/build -DCMAKE_BUILD_TYPE=Release
cmake --build tools/diagnostics/build --target detector_check.pcie -j2
img=data/showcase/mckinney-frame72.jpg
python3 demos/cascade/run.py "$img" --target bus --detect-only
python3 demos/cascade/run.py "$img" --target zebra
```

选择公交车为正例，斑马为反例。阈值默认 0.5，可设置为 0.25–1，底层检测器仅返回分数严格大于 0.25 的候选。首条命令只检查命中事件，状态应为 `review_pending`；第二条在这张图上应为 `no_match`。两条命令都只需小模型。

## 在 RK3588 准备文本生成

按[原生 LLM 准备步骤](../llm/README.md#在-rk3588-准备原生问答)下载权重、编译可执行文件并完成一次文本问答，再运行下面的检测触发示例。

## 选单卡或双卡

默认两阶段都在检测卡上。下例的随仓图片用 bus 作为触发类别。

```bash
# 双卡。卡 0 检测，卡 1 根据检测结果写摘要
python3 demos/cascade/run.py "$img" --target bus --detector-device 0 --review-device 1

# 单卡。两个阶段都用卡 0
python3 demos/cascade/run.py "$img" --target bus --detector-device 0 --review-device 0

# 若已经准备 VLM 的权重、processor 和 ARM PCIe SAIL，可让卡 1 看原图复核
python3 demos/cascade/run.py "$img" --target bus --detector-device 0 --review-device 1 --reviewer vlm
```

每次运行创建自己的目录，终端会打印路径。`detections.json` 保留全部检测框（左上角 x、y、宽、高），`event.json` 保存图像 SHA256、设备编号和命中记录。文本生成成功时状态为 `reported`，看图复核完成为 `reviewed`。两者都有原始提示、回答和生成指标。`detector_process_elapsed_s` 记录从启动检测进程到退出的秒数，包含模型加载和图片处理。检测结果与输入文件名不符，或类别、分数、框坐标无效时，程序将事件标为 `error`。失败时保留阶段、错误与已有结果，并返回非零退出码。换卡前用 `bm-smi --noloop` 确认实际卡号。[视觉语言模型准备说明](../vlm/README.md)

## 这台开发板跑出的结果

2026-12-11 用官方 `zidane.jpg`、阈值 0.5 和卡 0 上的 YOLOv8s，得到两个 person 框。Qwen 在同卡和卡 1 都生成了“类别为 person，数量为 2，最高置信度为 0.87”的摘要。选择 zebra 时跳过生成。随仓街景的视觉复核已在本机完成，结果见下节。

另用一路官方 1080p24 视频持续运行 YOLOv8s，Qwen2.5-1.5B INT4 用同一提示生成四季描述，每种配置各测一次。下表的问答窗口从提交提示到模型回到下一次提问，检测帧按主机单调时钟落入该窗口计数。

| 模型部署 | 首 token | Qwen 生成速度 | 问答窗口内完成的 YOLO 检测 |
| --- | ---: | ---: | --- |
| 仅 Qwen，卡 0 | 0.343 秒 | 27.63 token/s | 无检测任务 |
| YOLO、Qwen 都在卡 0 | 0.284 秒 | 26.90 token/s | 2.18 秒内 62 帧 |
| YOLO 在卡 0，Qwen 在卡 1 | 0.249 秒 | 32.92 token/s | 1.80 秒内 43 帧 |

同卡双进程都已加载、尚未提交提示时，`bm-smi` 对卡 0 显示 **1466 / 14781 MB**。这是一次驻留采样。短窗口内可能包含追赶处理的帧；持续吞吐、峰值显存、长上下文和多路容量需分别测量。同卡方案适合先用一张卡跑通业务，双卡方案可把持续的视频检测与偶发生成分开调度。

## 两个模型同时运行时看什么

上面的单图命令等检测进程退出后才启动大模型。要观察同时驻留、同时有业务进展，先在一个终端让 YOLO 持续分析视频，在另一个终端启动 Qwen，并给两个进程同一个卡号。改变 Qwen 的卡号就能测双卡分工。

两个终端都从仓库根目录开始。在第一个终端连续运行一路检测，等待终端显示已进入测量阶段。这里显式给出样片的 24 FPS，兼容早期板端部署。

```bash
bash demos/yolov8/build.sh
Y=third_party/sophon-demo/sample/YOLOv8_plus_det
python3 demos/yolov8/runner.py --device 0 --steps 1 --mode analysis \
  --input "$Y/datasets/test_car_person_1080P.mp4" --target-fps 24 --min-fps 24 \
  --bmodel "$Y/models/BM1684X/yolov8s_int8_1b.bmodel" \
  --warmup 5 --duration 60 --window 10 --measure-only
```

在第二个终端运行同卡文本生成，看到 `Question:` 后输入问题，例如“用中文写四句话，介绍北京的春夏秋冬。”。记录答案与终端的 `first token latency`、`speed`，输入 `exit` 退出。双卡对照把下面的 `-d 0` 改成 `-d 1`，其他条件相同。

```bash
Q=third_party/sophon-demo/sample/Qwen
"$Q/cpp/qwen_bmlib/qwen_bmlib.pcie" -d 0 \
  -m "$Q/models/BM1684X/qwen2.5-1.5b_int4_seq512_1dev.bmodel" \
  -t "$Q/python/token_config/tokenizer.json"
```

用同一段视频、提示、上下文分别测 YOLO 单跑、Qwen 单跑、同卡共跑和分卡共跑。记录生成回答的时间区间，并统计该区间内 `detections.jsonl` 的完成帧数；再比较首 token 延迟、生成 token/s、最慢检测窗口和单卡内存占用。应用同时取得进展说明可以共享一张卡，硬件指令的调度方式需用底层跟踪另测。

## 用 2026 年街景生成告警摘要

```bash
python3 demos/cascade/run.py data/showcase/mckinney-frame72.jpg --target bus --detector-device 0 --review-device 1
```

2026-12-11，单张 960×540 JPEG，卡 0 的 YOLOv8s INT8 找到一个过 0.5 阈值的公交车框，最高置信度 0.7842。卡 1 的 Qwen2.5-1.5B INT4 回答“检测器报告：类别为 bus，数量为 1，最高置信度为 0.78。”首 token 0.246 秒，30.70 token/s；生成进程从启动到退出 4.74 秒，包括加载。运行 ID 为 `event-oobk97vf`。换 `--review-device 0` 即为单卡串联。

将上面的命令加上 `--reviewer vlm` 并使用[视觉模型环境](../vlm/README.md)，大模型会直接读取同一张 JPEG。双卡复核实测首 token 3.009 秒、11.524 token/s；两阶段都在卡 0 时为 3.442 秒、11.530 token/s。两次回答均为“是的，图中可以看到一辆红色的有轨电车。”车辆颜色可对照原图，车辆是否有轨仍需其他证据。复核拿到的是原图，LLM 转述只拿到检测数值。

双卡各一路 YOLOv8s 直播保持运行时，另在卡 1 依次验证了文本生成和单图复核。文本生成首 token 0.227 秒、23.67 token/s，同期卡 1 的直播检测增加 147 帧。单图 YOLO → VLM 复核首 token 3.072 秒、9.308 token/s，同期直播检测增加 538 帧，短窗口内检测曾降到 15.5 FPS。单图任务内部先检测、再复核；与独立直播 YOLO 的运行时间有重叠。详见[实测记录中的 concurrent_live_showcase](../../data/showcase/board-results.json)。

## 从视频抓拍触发跨卡复核

2026-12-11 在 RK3588 上使用 McKinney 1080p24 随仓视频。卡 0（PCIe 2.0 ×1）运行 YOLOv8s INT8，首次命中公交车时保存事件帧与局部 JPEG，RK3588 将局部图交给卡 1（PCIe 3.0 ×2）的 Qwen2.5-VL-3B。另用 Qwen2.5-1.5B 转述同一个事件的类别和分数。两种复核任务在卡 1 顺序执行，视频检测在卡 0 持续运行。两卡原有 YOLO 网页直播也同时运行。

| 输入卡 1 的内容 | 实际回答 | 首 token | 生成进程耗时（含加载） | 同期卡 0 新增检测进程 |
| --- | --- | ---: | ---: | --- |
| 帧 0 的车辆局部图，292×234，27,384 字节 | 图片中最显眼的车辆是红色和白色的，装饰有美国国旗图案。 | 3.199 秒 | 20.47 秒 | 477 帧，23.16 FPS |
| 本次抓拍的类别 bus、一个目标、分数 0.90 | 检测到一辆类别为bus，置信度为0.90的目标。 | 0.232 秒 | 4.90 秒 | 110 帧，21.79 FPS |

整帧 JPEG 为 461,792 字节，命中分数 0.89795。图片可核对红白车身和红白蓝装饰；“美国国旗图案”是模型的解释。负例改用 zebra，同一视频的 176 条检测记录没有触发复核。本次仅测首次命中和一次负例，复跑 ID 为 `split-event-qv266epo`。
