# 用 BM1684X 回答一个文本问题

这个练习把一段文字交给 Qwen2.5-1.5B，由卡 0 逐个生成 token。RK3588 负责分词、组织对话和显示答案。输入、输出都是文本，无需摄像头或显示器。

**验证状态**　Qwen2.5-1.5B 的原生 C++ BMRuntime 入口已在 RK3588 上生成中文回答，也已与 YOLOv8s 同卡并发运行。要复跑已测路径，见[原生编译和同卡运行](../cascade/README.md#在-rk3588-准备文本生成)。下文为 Python SAIL 路径，当前系统 Python 环境仍待配置。

## 原生单卡问答与板测

先按[权重下载与原生编译](../cascade/README.md#在-rk3588-准备文本生成)后，从仓库根目录运行。程序打印中文答案，同时在唯一结果目录保存 `answer.json`、完整提示和原始 `review.log`。

```bash
python3 demos/llm/run.py --device 0 --question '用中文写四句话，介绍北京的春夏秋冬。'
```

2026-12-11 在双卡开发板另指定 `--device 1`，RK3588 + 卡 1，Qwen2.5-1.5B INT4、单芯、上下文 512 token，一轮无历史短提示。首 token 0.238 秒，生成 30.24 token/s。实测回答以“北京，四季如画”开头，只写了两句，未完全遵守四句话的要求。输出内容和性能应分别验收。运行 ID 为 `llm-5tlnywz4`。另在卡 0 运行同一问答，bm-smi 约每 0.5 秒采样一次，记录到用量从 78 MB 升至最高 1394 MB。卡 0 的单跑及同卡视频并发对照见[三组实测数据](../cascade/README.md#这台开发板跑出的结果)。

## 准备运行环境

在主控仓库根目录开始。官方样例位于 `third_party/sophon-demo/sample/Qwen`。板上已有官方仓库时可复用；首次获取见[官方依赖源码](../../docs/setup.md#公共工具与依赖源码)。YOLO 的准备脚本只获取视觉检测资源。

按官方 Python 说明的 **ARM PCIe** 步骤给选用的 Python 环境安装匹配的 SAIL、分词器及依赖。运行 `python3 -c "from sophon import sail; print(sail.EngineLLM)"` 应能打印类名。两张卡分别分配设备内存；本练习选择单卡模型。先用 `bm-smi --noloop` 检查卡号及占用。[官方环境说明](https://github.com/sophgo/sophon-demo/blob/4ecbee3753df19ba93211934eff1f13e47553d44/sample/Qwen/python/README.md)

## 准备模型并提问

已安装官方资源下载工具 `dfss` 时，在以下目录下载一个 BM1684X 权重文件。已有同名完整文件时可跳过下载。分词器使用这版官方样例随附的 `python/token_config/`。

```bash
ROOT="$PWD"
QWEN="$ROOT/third_party/sophon-demo/sample/Qwen"
mkdir -p "$QWEN/models/BM1684X"
(cd "$QWEN/models/BM1684X" && python3 -m dfss \
  --url=open@sophgo.com:sophon-demo/Qwen/qwen2.5/qwen2.5-1.5b_int4_seq512_1dev.bmodel)
(cd "$QWEN/python" && python3 qwen.py --config "$ROOT/demos/llm/qwen-1.5b.yaml")
```

在 `Question:` 后输入“只回答城市名：中国的首都是哪里？”，观察是否输出“北京”。输入 `clear` 清除对话，输入 `exit` 结束。配置文件指定卡 0、512 token 上下文和贪心解码；需要换卡时修改 `dev_ids`。上下文预算包含提示、历史对话及生成内容。

## 怎样记录一次有效测试

从空对话开始，保存模型 SHA256、卡号、提示和完整答案。分别记录加载耗时、提问到首个输出 token 的时间、后续生成的 token 数与耗时，并记录运行峰值显存。改提示长度时保持模型与生成设置一致。首答通过后再测一轮追问和退出后的设备内存回收。[模型来源](https://github.com/sophgo/sophon-demo/blob/4ecbee3753df19ba93211934eff1f13e47553d44/sample/Qwen/scripts/download.sh) · [单图问答](../vlm/README.md)


要按检测结果触发大模型，可继续运行[大小模型协作示例](../cascade/README.md)。
