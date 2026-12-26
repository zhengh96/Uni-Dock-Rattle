# 公开 CPU 预览版的 TYK2/EJM42 复跑

本扩展在合成丙烷示例通过后，从同一份发布源码附件中取出两个已核验的公开脚本。它从上游 [bd2c5a87](https://github.com/dptech-corp/unidock-agent/tree/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_engine/test/data/ff_minimize/tyk2) 匿名获取两个 DMS 输入。请先确认本地使用这些输入的权限。仅检验固定历史示例的重现性，受体有已知氢标注问题，不能据此判定科学精度、速度或形式化覆盖率。

## 操作

使用原复跑工具支持的 Linux x86-64 AVX2 主机、CPython 3.12、curl 及可信空目录，给两个虚拟环境预留至少 2 GiB。将 `tyk2.py` 放在原版 `rerun.py` 旁边。按独立获得的摘要核实脚本。先执行原版命令，已成功的原目录可直接从第二条开始。仅在自己的可信机器上读回本人保留的目录。全程无需登录，脚本不会上传结果。

```bash
python3.12 -IB rerun.py run attempt
read -r -p 'REPORT_SHA256> ' pin
python3.12 -IB tyk2.py attempt "$pin" tyk-run
read -r -p 'TYK2_REPORT_SHA256> ' tyk_pin
python3.12 -IB tyk2.py attempt "$pin" tyk-run --check "$tyk_pin"
```

两次提示分别输入对应命令结束时另行保存的 64 位十六进制摘要。不要从待核验目录重新生成。tyk-run 必须是 attempt 外的新目录，不要挪动、重命名或复用。预检验证原工具、安装资产、轮子、源码中的驱动及丙烷运行记录。使用已核轮子和锁文件重新离线安装，再通过 GitHub Contents API 下载 TYK2 输入。网络失败时 curl 最多重试一次。传输完成后逐项比对固定 SHA-256，全部相符才运行两次单核搜索。最后一条仅在已有环境中核对原件、公开读回、输入输出及摘要，不下载或重新搜索。

## 判据与回执

预期各次三姿势，按名次的 pose_score 为 −4.155、−3.751、−0.661，两个独立 SDF 的 SHA-256 都为 `224df08cc8c34bef4283f07d3871a20adf21233f615b0639940b4fb829172dff`。核对 TYK2 回执自身绑定的绝对路径，故不同目录的回执和报告摘要不要求一致。成功须全部命令返回 0，失败应保留原目录和退出码。

请在原回执模板中附记 TYK2 的执行方及其与发布方的关系、操作系统、环境、起止时间、脚本版本、每次命令和退出值、重试与差异。仅在本人同意的范围内提供 `tyk-run/report.json` 和独立保存的摘要。请勿转发整个运行目录，其中可能含本机路径、日志和受分发条件约束的输入。工具仅核验技术材料，无法独自证明执行方独立、环境未被篡改或真实运行历史。
