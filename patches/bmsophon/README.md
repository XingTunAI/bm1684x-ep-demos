# BM1684X 温控空指针修复

适用于 sophon-driver_0.5.1-LTS-rk3588fix2_arm64.deb 中的 bm_attr.c。

当板型没有 VFS 表时，温控切换到中间频率会访问空的 p_data。补丁保护两处频率表访问，无表时使用 boot_info.tpu_min_clk，继续执行温控降频。

修复依据为 2026-10-20 在 192.168.5.181 上留存的驱动修复。这里采用等价的显式条件写法。历史验证属于原板端修复，本仓库补丁已通过原包源码的应用校验，fix3 已通过 223 的 RK3588 SDK 交叉编译及 deb 内容校验，板端安装与高温复测待完成。

## 应用到构建源码

在解包或备份后的驱动源码目录执行，PATCH 指向本仓库补丁的绝对路径。

```bash
PATCH=/path/to/bm1684x-ep-demos/patches/bmsophon/0001-thermal-null-vfs.patch
git apply --check "$PATCH"
git apply "$PATCH"
```

该目录应直接包含 bm_attr.c。随后使用目标内核配套的 SDK 驱动构建和打包流程生成新 deb，赋予新版本号，并验证温控与重启加载。源码补丁应用后，需要重新构建驱动才能生效。

## SDK 包位置

SDK 包目录为 `data/sdk/sophon-debs-0.5.1_LTS/`，其中的 deb 包纳入 Git 跟踪。

| 文件 | 用途 |
|---|---|
| sophon-driver_0.5.1-LTS-rk3588fix3_arm64.deb | 包含温控空指针修复的驱动源码包 |
| sophon-libsophon_0.5.1-LTS_arm64.deb | 运行库 |
| sophon-libsophon-dev_0.5.1-LTS_arm64.deb | 开发头文件与配置 |
| sophon-mw-sophon-ffmpeg_0.14.0_arm64.deb | FFmpeg 运行组件 |
| sophon-mw-sophon-ffmpeg-dev_0.14.0_arm64.deb | FFmpeg 开发组件 |
| sophon-mw-sophon-opencv_0.14.0_arm64.deb | OpenCV 运行组件 |
| sophon-mw-sophon-opencv-dev_0.14.0_arm64.deb | OpenCV 开发组件 |

当前 install_sdk.sh 选择 fix3 驱动包。独立补丁保留用于审核或向旧版源码移植，fix3 源码已含修复。

## fix3 构建记录

源码提交 `6dca4c136db4434140577c0584c7ffeabed150ae`，作者与提交者为 `qiupeiqin <qiupeiqin@cs-t.cn>`。包 SHA-256 为 `2216a932e49a1ff03f04ebae159845b9b8dfb1937b1decc0cd79d87d9140e2a9`。包内 MD5 清单已按清理后的实际文件重新生成并全部核验。

服务器独立 `output/arm64/bmsophon.ko` 因文件权限未刷新；本 deb 为经交叉编译检查的 DKMS 源码包，安装时按目标内核重新编译。
