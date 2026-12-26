# 从公开发行页安装 Uni-Dock-Rattle 并复跑合成示例

本工具检验 Linux CPU 预编译包在一台新机器上能否安装、执行两次相同的单核搜索，并按公开检查器和固定参考输出读回结果。输入由公开脚本在本机生成。无需内部仓库、分子数据、GPU 或工具链。脚本不会上传回执。

## 最短步骤

准备一台由复现方控制的 Linux x86-64 机器，要求 AVX2、glibc 2.28 或更高版本、CPython 3.12（含 venv、ensurepip 和 SQLite serialize）、curl、系统根证书和 RDKit 所需系统库。使用普通用户、新建的可信目录及允许执行程序的文件系统，建议预留 1 GiB。需要直连 GitHub 及其发行资产站点、PyPI 与文件站点。脚本使用独立 HOME，清除代理和 Python 环境变量，不继承用户 pip 配置。

1. 取得本目录的 `rerun.py` 并核对独立保存的工具摘要。可选负控还需要 `controls.py`。随附的 `SHA256SUMS` 可发现文件传输错误，不能代替可信来源。不要直接使用他人的安装目录。
2. 在放置脚本的目录执行以下命令。`attempt` 须不存在。脚本下载两份发行资产，先核对 SHA-256 再解压，创建虚拟环境，从 PyPI 下载锁定的四个二进制轮子并离线安装。随后运行版本检查、合成搜索和官方示例读回。命令成功时最后一行给出 `REPORT_SHA256`。

```bash
python3.12 -IB rerun.py run attempt
```

3. 把该行的 64 位小写摘要独立保存在运行目录以外。以下命令使用**那次运行时保存的值**，不要从待核验目录重新计算。按提示只粘贴摘要。第二步负控可选。

```bash
read -r -p 'REPORT_SHA256> ' pin
python3.12 -IB rerun.py verify attempt "$pin"
python3.12 -IB controls.py attempt "$pin"
```

4. 填写 [复跑回执](RECEIPT.md)，记录执行方、独立性、操作环境、命令、各次退出码、失败和偏离。仅按本人同意范围提供脱敏回执和 `attempt/report.json`。原日志可能含有本机路径，留在复现方。

## 如何判读

- `run` 成功须退出 0，`attempt/report.json` 包含版本、工具和资产摘要、原生引擎摘要、轮子摘要、公开示例回执摘要和两次输出摘要。报告含时间戳，运行环境和日志也可能改变示例回执。无需与他人的报告摘要相同。
- 公开示例在六点合成口袋中搜索丙烷骨架，种子 12345，单工作线程，两个全新输出目录。官方脚本检查分子图、刚体距离、质心、有限评分、顺序与非零相互作用。此工具另要求两个独立的 SDF 文件各含三个姿势，均匹配下表的固定摘要。若公开检查器通过但输出摘要不同，记录为“示例通过，逐字节复现未通过”，保留原始输出调查。
- `verify` 退出 0 并显示相同的 `VERIFIED_SHA256` 表示本次报告、下载包、CPU 清单与文件、锁文件及示例脚本、四个轮子和示例输出通过离线核对。它只读取上述材料，不重新执行引擎，不重新解析姿势或核验整个虚拟环境，也不能证明报告出自独立人员。
- `controls.py` 在同文件系统的临时副本上测试错误摘要、改动的发行资产和轮子、清单、引擎、脚本、回执、第二份 SDF，以及两份 SDF 实为同一文件的情形。每个反例须在预定位置退出 2，原件复核仍应通过，负控程序整体退出 0。
- 若失败，先按末行提示查看对应阶段的 `.log`，记录脱敏报错。遇到特定传输错误会从同一 GitHub 发行页的资产 API 再取一次，仍使用相同 SHA-256 校验。摘要不一致时直接停止。不要替换版本或降低判据。保留失败目录，用别的空闲名称重试。

## 固定版本和证据范围

[公开发行页](https://github.com/zhengh96/Uni-Dock-Rattle/releases/tag/v0.1.0-cpu-preview)的标签为 `v0.1.0-cpu-preview`，记录的公开提交为 [26234a8d450b6630f8eae1e5ec5280a34f134e8d](https://github.com/zhengh96/Uni-Dock-Rattle/tree/26234a8d450b6630f8eae1e5ec5280a34f134e8d)。工具固定两个发行资产的内容，不依赖当前默认分支，不在线核实标签是否移动。源码发行包与该标签的 README 有差异，示例脚本及运行锁一致。命令行显示的 0.4.8 是兼容接口版本，程序自身版本为 0.1.0。

|对象|SHA-256|
|---|---|
|unidock-rattle-0.1.0-linux-x86_64.tar.gz|`fe006ad26eb647259638ed9a035143edbf2633c5ea73ed7a93118ed1b3391a5c`|
|Uni-Dock-Rattle-0.1.0-source-final2.tar.gz|`3a7edebb2ca6249e0ffb557472266120c2541dd8abb308ae6b9fbab5a100736f`|
|manifest.json，含 25 个文件条目|`9dcab3015622a81fd8cb0ab2afea34c79ac5de92ebc35b38dd37e307330e93f2`|
|libexec/dock|`1c434c382186dc70e652f85a5486ee06e02d83c159072b186b22274768dafc35`|
|源码包根目录 requirements.lock|`9aa2c39a7f5a73fd907352d3d378435d97aa2ad71404fdd92f86b44dfeb014b9`|
|两次 propane_1.sdf 各自摘要|`0fd55e8f1c20808cf15dbb3980ff94d0310dd0c95f4e977f4739b9142ec6d95d`|

资产摘要可与[公开校验表](https://github.com/zhengh96/Uni-Dock-Rattle/releases/download/v0.1.0-cpu-preview/SHA256SUMS)比较。清单和引擎摘要来自已核对的该版公开包，未取得独立构建者签名。[公开合成示例](https://github.com/zhengh96/Uni-Dock-Rattle/blob/26234a8d450b6630f8eae1e5ec5280a34f134e8d/docs/preview-portable.md)列出的历史包另有清单和引擎，不能用其摘要替代本版。只复用了公开示例的预期 SDF，并在本版上逐次核对。

此检查没有实验参考姿势，不能据此推定对接精度、计算性能、已验证内核的 CPU 时间覆盖率或源码可重建性。真实示例需另行确认数据使用授权，受限评测面板及原始记录未随附。第三方独立复现另需外部执行人以自己控制的环境运行并给出可核验回执。
