# 7　Qwen2.5 文本问答

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　命令在 RK3588 的仓库根目录执行。

本例在指定卡上加载 Qwen2.5-1.5B INT4，输入一行中文并读取回答。模型支持 512 token 上下文。准备[第 2 节](02-sdk-checks.md)的 sophon-demo 源码、BMRuntime 开发包及 ARM64 tokenizer。缺少下载工具时，在当前 Python 环境运行 `python3 -m pip install dfss`。

```bash
Q="$PWD/third_party/sophon-demo/sample/Qwen"
mkdir -p "$Q/models/BM1684X"
QMODEL=qwen2.5-1.5b_int4_seq512_1dev.bmodel
QURL=open@sophgo.com:sophon-demo/Qwen
(cd "$Q/models/BM1684X" && python3 -m dfss \
  --url="$QURL/qwen2.5/$QMODEL")
(
  set -e
  cd "$Q/cpp"
  python3 -m dfss --url="$QURL/cpp/third_party.zip"
  python3 -m zipfile -e third_party.zip .
  cmake -S qwen_bmlib -B qwen_bmlib/build -DTARGET_ARCH=pcie \
    -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_EXE_LINKER_FLAGS="-L$PWD/third_party/lib_soc"
  cmake --build qwen_bmlib/build -j2
)
```

`TARGET_ARCH=pcie` 选择 PCIe SDK；归档内的 `lib_soc` 提供 ARM64 tokenizer 静态库。确认得到 `cpp/qwen_bmlib/qwen_bmlib.pcie`，同时保留官方 `python/token_config/tokenizer.json`。

```bash
python3 demos/llm/run.py --device 0 \
  --question '用中文写四句话，介绍北京的春夏秋冬。'
```

同一问题在卡 0 上从开始处理到输出首个 token 用时 0.210 秒，后续生成速度为 27.30 token/s。卡 1 分别为 0.238 秒和 30.24 token/s，包含加载在内的进程总用时为 5.80 秒。卡 1 的回答以“北京，四季如画”开头，实际写了两句。另一次卡 0 测试中，`bm-smi` 采样读数从 78 MB 升至 1394 MB，进程退出后回到 78 MB。

结果位于 `data/results/llm/`。核对 `answer.json` 的 `status=reported`、实际回答和生成指标。更换卡号用 `--device`，超过短上下文时缩短提示。若提示缺权重、报告没有完整回答或超时，先检查模型、tokenizer、可执行文件权限，再查 `review.log`。[文本示例与原生构建说明](../../demos/llm/README.md)
