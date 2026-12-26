# Uni-Dock-Rattle CPU 开发预览版独立复跑

本补充工具包供独立执行人复核两个示例，未随 GitHub 标签分发。仅需公开发行物、公开上游输入和公开 Python 依赖。无需向发布者提供账号、远程权限或原始数据。从可信 Git 检出使用时，请把整个 `examples/preview-replay` 目录复制到仓库外的私有可执行目录，在副本中运行 `sha256sum -c INVENTORY`。若用单独分发的工具压缩包，先比对经独立渠道提供的压缩包摘要，在新目录解压后执行同一检查。在自己控制的可信 Linux 主机上操作，不接受他人预制的运行目录。

1. 先读 [README.md](README.md) 的环境要求。至少为两个环境预留 2 GiB。按 [TYK2.md](TYK2.md) 的命令顺序，从全新安装开始运行一次丙烷流程和一次 TYK2 流程。两份说明的第一条安装命令相同，不要重复创建 attempt。
2. 各自保存两次运行的输出和摘要，按两份说明执行读回。用 [RECEIPT.md](RECEIPT.md) 记录合成示例，按 [TYK2.md](TYK2.md) 另附真实示例记录。保留所有失败。命令通过只证明本机两个固定示例的技术复现。
3. 本工具不含受控实验面板、任何安装包、分子或结果数据。无法用这两个示例验证 396 体系的正式精度、速度或形式化执行时间占比。

## 与公开文档配合时的版本核对

- [公开标签](https://github.com/zhengh96/Uni-Dock-Rattle/tree/v0.1.0-cpu-preview)为 26234a8d450b6630f8eae1e5ec5280a34f134e8d。6ed20966 是导出来源。CPU 资产 SHA-256 为 fe006ad26eb647259638ed9a035143edbf2633c5ea73ed7a93118ed1b3391a5c。无需下载可选镜像。
- 该包的 manifest.json 摘要为 9dcab3015622a81fd8cb0ab2afea34c79ac5de92ebc35b38dd37e307330e93f2，数值程序为 1c434c382186dc70e652f85a5486ee06e02d83c159072b186b22274768dafc35。运行文档中 e386facc 和 47cbcc98 属于历史构建。摘要用于核查字节，不能替代独立的构建者签名。
- 手动操作时，用已核对的源码目录定义 project，按运行锁安装 `python -I -m pip install --require-hashes --only-binary=:all: -r "$project/requirements.lock"`。在运行目录完成检查后，若需要复制项目下的相对路径，先执行 `cd "$project"`。
