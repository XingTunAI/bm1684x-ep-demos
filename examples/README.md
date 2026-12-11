# 在 RK3588 上调用 BM1684X

这些程序运行在 RK3588 Linux 主机上。命令中的设备编号决定使用哪张 PCIe 卡。第一次使用可从设备枚举和 4 KiB 数据往返开始，这两步只需 SDK，不需要模型、媒体文件或显示器。

## 从源码到第一次调用

按[环境准备](../docs/setup.md)安装驱动、libsophon 与 SOPHON OpenCV/FFmpeg 开发包，在**板端仓库根目录**执行以下命令。构建使用 g++ 和 C++11。若 SDK 安装位置不同，可在[构建脚本](build.sh)中查看 `SOPHON_SDK`、`SOPHON_OPENCV` 和 `SOPHON_MEDIA` 三个环境变量。

```bash
bash examples/build.sh
examples/build/device_info
examples/build/memory 0
```

看到 `device=0 chip_id=0x1686` 后，内存示例应打印 `device=0 verified_bytes=4096`。第一步证明主机能申请这张卡，第二步证明同一批数据可以经 PCIe 写入、读回并逐字节核对。设备编号以本机输出为准。

## 选择下一项 SDK 能力

继续执行 `examples/build/bmcv 0` 可核对裁剪与缩放后的像素，执行 `examples/build/jpeg 0` 可核对 JPEG 编解码后的亮度。点下面的源码链接即可对照每一步 SDK 调用。

| 要调用的能力 | 核心调用顺序 | 怎样判断成功 |
|---|---|---|
| [枚举与选卡](device_info/main.cpp) | `bm_dev_getcount` → 对每个编号调用 `bm_dev_request` → `bm_get_chipid` → `bm_dev_free` | 每张卡输出一行设备编号和芯片 ID，后续命令选其中一个编号 |
| [卡上内存与 PCIe](memory/main.cpp) | `bm_malloc_device_byte` → `bm_memcpy_s2d` → `bm_memcpy_d2s` → `bm_free_device` | 程序逐字节比对主机源数组与回读数组，输出 `verified_bytes=4096` |
| [VPP 裁剪和缩放](bmcv/main.cpp) | 建立两张设备图 → 上传 256×256 灰度图 → `bmcv_image_vpp_convert` → 回读 64×64 结果 | 裁出中间 128×128 ROI 并缩小一半，核对 4096 个像素的条带位置与亮度 |
| [JPU 编解码](jpeg/main.cpp) | 上传 YUV420P 三个平面 → `bmcv_image_jpeg_enc` 输出主机码流 → `bmcv_image_jpeg_dec` 还原设备图 → 回读像素 | 检查图像尺寸与左右测试块的亮度，输出码流字节数；有损编解码允许小幅亮度差 |
| [视频解码与编码](video/main.cpp) | 指定卡打开 `VideoCapture` → `read` → 同卡 `VideoWriter::write` → `release` → 重新解码核对 | 输出可播放的 MP4 和实际核验帧数，示例每次最多处理 25 帧 |
| [TPU 推理](inference/main.cpp) | `bmrt_create` → `bmrt_load_bmodel` → 查网络和张量 → `bmrt_launch_data` → `bmrt_destroy` | 检查返回状态与输出 shape，打印网络名、输出名及首字节 |

## 生成素材，运行视频示例

没有摄像头或视频文件也可运行。下面用板端 SOPHON FFmpeg 生成测试图案，显式选择 `jpeg_bm`、`h264_bm` 或 `hevc_bm` 编解码器。文件写到本次新建的临时目录。再用 C++ 示例读 H.264、输出 H.265。最后可将 `clip.mp4` 取回电脑播放。

```bash
out=$(mktemp -d)
bash examples/jpeg/run.sh 0 "$out/test.jpg"
bash examples/video/run.sh 0 h264 "$out/input.mp4"
bash examples/video/run.sh 0 hevc "$out/hevc.mp4"
examples/build/video 0 "$out/input.mp4" hevc "$out/transcoded"
echo "$out/transcoded/clip.mp4"
```

命令行调用见 [JPEG 脚本](jpeg/run.sh)与[视频脚本](video/run.sh)。解码器的设备参数放在 `-i` 之前，编码器的设备参数放在输出侧。测试图案由主机生成，编码端使用 `-is_dma_buffer 0`，验证时解码端用 `-zero_copy 0` 回读像素。视频脚本检查能实际解出 25 帧，JPEG 脚本检查单帧灰度图为 307200 字节。C++ 入口采用 SDK 的 BGR Mat 路径，在同一张卡上解码和编码；需要保留设备图像的应用可参考[共用解码实现](../demos/common/device_capture.hpp)。

## 用自己的模型与设备编号

准备好 [BM1684X 模型](../data/README.md)后运行以下命令。推理示例使用单网络、单 stage、单输入和单输出的静态 bmodel，从模型元数据取得缓冲区大小。输入和输出位于 RK3588 内存，`bmrt_launch_data` 完成传输与同步推理。全零输入用于验证模型调用与输出布局。实际目标检测的预处理、颜色顺序、量化和检测框还原见 [YOLOv8](../demos/yolov8/README.md)。

```bash
model=third_party/sophon-demo/sample/YOLOv8_plus_det/models/BM1684X/yolov8s_int8_1b.bmodel
examples/build/inference 0 "$model"
```

若枚举结果中有卡 0 和卡 1，可从同一主机并发调用。每个进程申请自己的设备句柄，分别等待退出并检查两个状态。

```bash
examples/build/memory 0 & first=$!
examples/build/memory 1 & second=$!
a=0; b=0
wait "$first" || a=$?
wait "$second" || b=$?
echo "device 0 exit=$a, device 1 exit=$b"
test "$a" -eq 0 && test "$b" -eq 0
```

## 移植到自己的程序

- 复制对应的 `main.cpp` 和[设备句柄头文件](device.hpp)，调整相对 include 路径。从 [build.sh](build.sh) 复制该程序对应的编译行。选卡与内存只需 `bmlib`，裁剪和 JPEG 另需 `bmcv`，推理另需 `bmrt`。视频程序使用 SOPHON OpenCV 的扩展 API。
- 内存示例中，`bm_device_mem_t` 描述卡上的分配，主机数组才可直接解引用。调整字节数时同时调整设备分配与两端数组。图像示例处理自定义宽高时，应按每平面的字节数与 stride 分配、拷贝或逐行填充，见 JPEG 回读代码。
- 同一条流水线上的图像、模型和设备内存绑定同一张卡。先释放图像、设备内存和 runtime，最后释放设备句柄。示例将这些步骤放在显式释放或作用域析构中，SDK 调用失败会以非零状态退出。
- 若枚举失败，先核对 `/dev/bm-sophon*`、驱动与权限。若模型加载失败，检查 bmodel 路径和目标芯片。若找不到 `*_bm` 编解码器，核对所用可执行文件是否来自 SOPHON FFmpeg。需要完整视频检测和浏览器预览时进入[综合视频墙](../demos/hdmi_wall/README.md)。

## 板端核验范围

2026-12-10 在 RK3588 Linux ARM64、libsophon 0.5.1 和媒体库 0.14.0 上编译运行。两张卡枚举 ID 为 0 和 1，芯片 ID 均为 `0x1686`。YOLOv8s INT8 的输出 shape 为 `1x8400x84`；原生 JPEG 示例回读亮度为 48 和 192；H.264、H.265 均完成 25 帧编码和读回。以上结果用于校验 SDK 用法。模型精度、长时间解码稳定性及多路容量需各自单独验收。


## 从单个接口走到业务示例

想练习 MP4 封装与成品回读，进入[硬件编码示例](video/README.md)。要观察模型连续生成 token，可用[文本问答](../demos/llm/README.md)；输入还包含图片时，进入[视觉语言模型](../demos/vlm/README.md)。

## 六个程序的单次运行记录

2026-12-11 在同一台 RK3588 以普通用户执行。下表从主机启动进程计到退出，各测一次，含 SDK 初始化、数据校验与释放；比较算子耗时或持续吞吐需要单独计时。

| 程序 | 数据、参数与核验值 | 进程耗时 |
| --- | --- | ---: |
| device_info | 枚举 2 张 BM1684X，芯片 ID 均为 0x1686 | 0.008 秒 |
| memory | 卡 0，4096 字节往返且逐字节相等 | 0.008 秒 |
| bmcv | 卡 0，128×128 ROI 缩到 64×64，四条色带、4096 像素核验通过 | 0.012 秒 |
| jpeg | 卡 0，256×256 合成图，质量 85，编码 1680 字节，读回亮度 48、192 | 0.015 秒 |
| inference | 卡 0，YOLOv8s INT8 B1，确定性输入，输出 shape 1×8400×84 | 0.239 秒 |
| video | 卡 0，随仓街景 1080p24，分别编码并重新解码前 25 帧；目标 2000 kbps | H.264 5.421 秒；H.265 5.364 秒 |
