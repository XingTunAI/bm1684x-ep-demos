# 第一次使用算能 BM1684X

## 修订记录

| 日期 | 作者 | 版本 | 修改说明 |
| --- | --- | --- | --- |
| 2026-12-10 | PQ Qiu | 未编号 | 说明 SoC 与 PCIe 的主控分工，梳理一帧视频的解码、推理和结果回读。 |
| 2026-12-11 | PQ Qiu | V1.0.0 | 建立修订记录，统一标注发布日期、署名和文档版本。 |

## 目录

- [先看谁在运行你的应用](#section-1)
- [从一帧视频看懂 API](#section-2)

<a id="section-1"></a>

## 先看谁在运行你的应用

SoC 模式下，BM1684X 自己就是主控，应用直接运行在板端。在 PCIe EP 模式下，应用运行在主控上，通过 PCIe 访问算力卡。按主板与卡型，可采用 BTB（板对板）或支持 PCIe 的 M.2 接口。一拖二、一拖四分别表示一台主机带两张、四张卡，实际装卡数随机型配置而定。

### PCIe 模式下，主机和算力卡如何分工

在本文的双卡样机中，RK3588 是主控，运行业务程序。程序按设备 ID 选择 BM1684X 卡，通过驱动提交任务并读取结果。一拖二或一拖四时，业务程序决定每路任务交给哪张卡。

BM1684X 执行分配给它的任务，可承担视频解码、图像处理和模型推理。哪些步骤放在卡上，取决于应用调用了哪些接口。

### YOLOv8s 样例怎样处理一帧视频

样例把视频流交给选定的卡解码，在同一张卡上缩放图像、补边并运行模型。RK3588 读回模型输出，筛选检测框、还原坐标，再把类别、置信度和坐标写入结果文件。

| 开发组件 | 在本样例中的用途 |
| --- | --- |
| 驱动与 BMLib | 驱动创建 /dev/bm-sophonN。BMLib 让应用按编号访问卡、申请显存和搬运数据。 |
| BMRuntime / BMRT | 加载编译好的模型并提交推理任务。张量是带有形状和数据类型的多维数组。 |
| BMCV | 在设备上对图像做缩放、补边和数值转换，准备模型需要的输入。 |
| 算能 OpenCV / FFmpeg | 读取视频并使用算能硬件解码。样例使用扩展接口，构建时要链接配套版本。 |
| TPU-MLIR | 在模型准备阶段使用的编译工具。运行已有兼容 .bmodel 的主机无需为此安装编译工具链。 |

选用驱动、运行库和开发包时，先确认机型和固件版本，再对照设备厂商为该固件提供的 SDK 清单。

算能开源代码：[libsophon 驱动与运行库](https://github.com/sophgo/libsophon) · [sophon-demo 算法样例](https://github.com/sophgo/sophon-demo) · [TPU-MLIR 模型编译器](https://github.com/sophgo/tpu-mlir)。

[模型转换参考    算能 TPU-MLIR 官方 ONNX 编译示例（按安装版本核对参数）](https://doc.sophgo.com/sdk-docs/v24.04.01/docs_latest_release/docs/tpu-mlir/quick_start/html/03_onnx.html)

<!-- pagebreak -->

<a id="section-2"></a>

## 从一帧视频看懂 API

API 就是程序可以调用的函数。先沿着一帧视频跟踪数据，再看每个函数的参数。表中步骤来自配套样例，调用片段省略了部分参数和错误处理。

### 启动时做一次：选卡并加载模型

| 动作 | 调哪个函数，拿到什么 |
| --- | --- |
| 选卡 | bm_dev_request(&handle, id) 申请指定卡。成功后，handle 代表程序对该卡的访问，后续操作用它指定设备。 |
| 建运行环境 | bmrt_create(handle) 返回推理上下文 ctx。可把它理解为加载模型、提交任务的工作环境。 |
| 加载并查询模型 | bmrt_load_bmodel(ctx, path) 加载文件。bmrt_get_network_info 返回网络的输入输出要求，用于准备图像和缓冲区。 |

### 每帧重复：图像进来，检测框出去

| 动作 | 数据如何变化 |
| --- | --- |
| 1    读取画面 | capture.read(yuv) 取得一帧。cv::bmcv::toMAT 转成 BGR，样例的 ImageView 借用图像供检测器处理。 |
| 2    整理输入 | bmcv_image_vpp_convert_padding 等比缩放并补边，bmcv_image_convert_to 转换像素数值，得到模型输入张量。 |
| 3    执行推理 | bmrt_launch_tensor 提交输入并指定输出。bm_thread_sync(handle) 等待任务完成，成功后才能读结果。 |
| 4    取回数字 | PCIe 模式下，bm_memcpy_d2s_partial 将输出从卡上复制到主机缓冲区。CPU 不能直接解引用设备地址。 |
| 5    生成检测框 | 检测器筛选候选框、去除重复框并还原坐标。业务层读取 class_id、score 和 xyxy，分别表示类别编号、置信度和两角坐标。 |

### 退出时释放，出错时定位

先等待任务结束，释放图像和张量等资源，再用 bmrt_destroy(ctx) 销毁上下文，最后用 bm_dev_free(handle) 释放设备。使用封装的检测器时由它管理这些资源，业务端无需重复释放。

设备申请失败时，在《BM1684X PCIe EP 使用指南》中检查卡号、节点和权限。模型能运行但视频打不开，查算能解码库和输入文件。能出框但位置或类别不对，查颜色顺序、补边、坐标还原和类别表。

[继续查参数    算能 BMRuntime 官方接口参考](https://doc.sophgo.com/sdk-docs/v23.10.01/docs_latest_release/docs/tpu-runtime/reference/html/bmruntime/runtime.html)
