# 梯度就绪抖动与通信分桶 / Gradient-readiness tails and communication buckets

**梁家聪（Jiacong Liang） · 独立研究报告与软件复现包 · v1.0.0 · 2026-12-03**

[终审报告](AUDIT.md) · [正式版本](https://github.com/111jc/14-jitter-buckets/releases/tag/v1.0.0) · [推荐引文](CITATION.cff) · [版本文件 SHA-256](SHA256SUMS)

**原生实验中，加入梯度就绪分布未改变均值法选出的布局。** 两个本地 CPU 进程运行真实 PyTorch DDP/Gloo 时，按完整轨迹 p95 选桶和按均值选桶都得到 `4+6 MiB`。在首次突发负载的独立测试中，它相对开发集调优的固定桶 `6+4 MiB` 慢 **8.07%**（配对 95% 区间 **3.61% 至 12.72%**），平均有效吞吐低 **7.25%**。只和原生默认桶比会得到 p95 降低 20.21% 的结果。

干净环境复测了全部 12 块、7,680 个训练步。突发负载 p95 为 **114.77 对 117.45 ms**，联合布局快 2.28%，但相对节省的 95% 区间为 **−5.97% 至 10.59%**。两次突发比较均未通过预设判据。低抖动复测中联合布局慢 21.06%［8.01%，41.50%］。每次采集分别计算区间。[复测结果](audit/retest-results.json)

受控回放给出了不同的结果。就绪和通信均值逐位置配平、两者都有突发时，联合 p95 目标相对调优固定桶快 **4.11%**。把校准集逐张量有效就绪时刻换成均值，保留逐步通信和步尾耗时，仍选出完全相同的 `1+4+5 MiB`。就绪突发而通信保持低抖动时，这套冻结布局相对固定桶的 p95 收益为零。因而该回放增益无法单独归因于梯度就绪波动。

| 场景 | 本法 p95 | 开发集最强常规基线 p95 | 节省，基线减本法 | p95 降幅与 95% 区间 |
|---|---:|---:|---:|---:|
| 低抖动回放 | 4.469 ms | 4.469 ms，均值模型 | 0 ms | 0% [0, 0] |
| 突发回放 | 5.511 ms | 5.747 ms，5 MiB 固定桶 | +0.236 ms | +4.11% [4.04, 4.17] |
| 低抖动 CPU/Gloo 墙钟 | 103.97 ms | 99.51 ms，6 MiB 固定桶 | −4.46 ms | −4.48% [−9.53, 0.37] |
| 突发 CPU/Gloo 墙钟 | 105.26 ms | 97.39 ms，6 MiB 固定桶 | −7.86 ms | −8.07% [−12.72, −3.61] |

四个常规基线是原生默认桶、调优固定容量、MG-WFBP 式均值模型、同信息同搜索预算的逐轨迹均值。另有相同桶数的均值解、逐输入边际 p95 及就绪信息消融。突发回放中，本法相对普通均值解的 p95 低 4.63%，但中位步时高 6.50%，吞吐低 4.71%。相对同桶数均值解的 p95 收益仅 0.91% [0.85, 0.97]。零抖动与带宽主导两项边界对照相对锁定基线均为零收益。

## 论文与证据入口

发布包 `jitter-buckets-artifact.zip` 包含双语 PDF/LaTeX、共享图表与文献、可执行代码、原始采集数据和验证记录。解压后可直接执行下方最小复现命令。

| 交付物 | 文件 |
|---|---|
| 中文 IEEE 会议论文 | [PDF](paper/zh.pdf) · [LaTeX](paper/zh.tex) |
| English IEEE conference manuscript | [PDF](paper/en.pdf) · [LaTeX](paper/en.tex) |
| 共同公式、图表及文献 | [排版与公式](paper/common.tex) · [图表数据](paper/generated/) · [共用 BibTeX](paper/references.bib) |
| 原生训练与静态优化实现 | [双进程训练、计时及规约校验](src/hardware.py) · [轨迹模型与枚举](src/replay.py) |
| 预设与测试前快照 | [开发设计](configs/design.json) · [判据与预算](configs/protocol.json) · [冻结的布局、基线和输入 SHA-256](configs/frozen.json) |
| 原始数据和采集说明 | [数据字典与划分](DATA.md) · [实机逐步双 rank 记录](data/hardware/) · [独立回放轨迹](data/simulation-test/) · [校验和](data/checksums.json) |
| 结果 | [全方法与护栏](results/methods.csv) · [对每个基线的配对区间](results/paired.csv) · [逐块结果](results/blocks.csv) · [独立改变两种抖动](results/mechanism.csv) · [就绪信息消融](results/readiness-ablation.json) |
| 代价与环境 | [环境与设备](logs/environment.json) · [原生耗时与热身](results/costs.json) · [各载荷通信探测](results/gloo-service.csv) · [运行日志](logs/) |
| 正确性 | [Lean 证明](proof/Partition.lean) · [工具链](proof/lean-toolchain) · [公理检查](logs/lean-axioms.log) · [单元测试](tests/test_replay.py) |
| 查新与许可 | [一手资料、版本和证伪条件](SOURCES.md) · [代码、数据、论文及权重说明](NOTICE.md) |

## 最小复现

在项目目录中执行以下一条命令。从归档轨迹重新计算原始实验及复测的论文数值只需 Python 与 NumPy，本次运行版本为 Python 3.13.13、NumPy 2.5.4。

```powershell
python scripts/reproduce.py
```

脚本先核对输入校验和及测试前冻结的源码，再逐数组核对全部合成测试轨迹，运行时间线测试和 Lean 求值样例的 Python 差分，重算双 rank 墙钟、按块配对区间、机制消融及两版共用图表，最后核对生成文件的摘要。原始轨迹记录可支持纯离线复算。

重新采集全部实机数据时，安装 [依赖](requirements.txt)，在同一环境运行以下命令。它在本项目 `tmp/fresh-*` 中执行一次新的开发、冻结及测试，不覆盖归档测量。硬件耗时会随设备和系统状态变化。

```powershell
python -m pip install -r requirements.txt
python scripts/fresh_run.py
```

原始测量从正确性探测到独立实机测试共约 17 分钟。每进程一个计算线程，固定 10 MiB 全量梯度，每步全局 64 个样本。开发筛选实际跑 3 个种子、每块 40 步，并给固定容量基线整个容量网格的墙钟反馈。独立测试共计 **7,680 个实际训练步**，另有 480 个热身步。七种标签中，四项选出完全相同的原生构造和布局，共用同一次实测。不要把逻辑标签数乘以步数当成实测数量。

## Reproducing the report

The [English PDF](paper/en.pdf) and [Chinese PDF](paper/zh.pdf) describe the same ten-tensor experiment. Run `python scripts/reproduce.py` with Python 3.13 and NumPy 2.5.4 to reselect the development layouts and recompute all primary results and the separate hardware repeat from the archived rank logs. Run `python scripts/verify_release.py` to check the released files. The [audit](AUDIT.md) records the scope, uncertainty and author/AI contributions. For native execution use the exact package versions in [requirements-lock.txt](requirements-lock.txt). A clean repeated execution of the frozen data collection uses `python src/hardware.py probe --out tmp/retest` and `python src/hardware.py test --out tmp/retest`. Hardware timing varies between acquisitions.

## 证明与编译

```powershell
.\scripts\proof.ps1
python scripts/build_papers.py
```

证明项目锁定 Lean 4.19.0，只依赖该版本自带的 Std。可在 `proof` 目录直接运行 `lake build`、`lake env lean Partition.lean`。三个命题分别证明已接受的分割展平后等于原序列、分组长度正确、原本仅出现一次的编号在输出中仍只出现一次。前提是有序且各位置编号唯一，所有进程加载同一合法布局。Python 对同一个稳定序列按累积边界切片；原生实现通过 DDP 重建后的 GradBucket 参数对象反查实际位置并逐步核对。Lean 的结论覆盖有序分割；真实通信与浮点数值分别由 Gloo 测试承担。

在 1–6 个张量上，Lean 与 Python 对 63 个合法布局和 24 个非法输入逐项相符。十张量的全部 512 个布局在真实 Gloo 上每 rank 共执行 2,816 次桶规约；逐进程、逐参数、逐偏移的哨兵数据精确核对求和、平均及放回位置。另对默认布局和非均匀布局各跑七个真实训练步，与拼接全局批量比较所有梯度和权重。两 rank 最坏绝对误差为梯度 2.91×10⁻¹⁰、权重 3.73×10⁻⁹；独立测试各方法逐步的两 rank 平均损失最大差为零。

论文编译需要 Tectonic（实测 0.17.0，内含 XeTeX/BibTeX）、IEEEtran 与中文字体。首次编译可能获取 TeX 资源。中文优先使用宋体、黑体、楷体，提供 Fandol 回退。脚本产出两份 PDF，校对公式、图表与参考文献编号。两版实际共用三条公式、三张表、一幅图和一个文献库。

## 实验范围与待验证项

本机为单台 Ryzen 7 8845HS，集成 Radeon 780M，无 CUDA 设备。真实通信是两个 CPU 进程间的 Gloo，计时包含异步通信、前反向与更新。物理网卡协商速率 2.5 Gb/s，测试时观测到的连接均在本机回环。10 MiB 探测的有效载荷中位速率约 0.167 GB/s。回放中的“毫秒”和模拟吞吐均来自生成的服务曲线。

双 GPU NCCL、本地 NVLink/PCIe 与跨两节点物理网络、较大 Transformer、混合精度及达到目标质量的训练时间均未测。下一次实机验证可各用一组同机双 GPU 与跨节点各一 GPU，在两种抖动、七个布局标签、12 块、每块 5+80 步下最多各跑 14,280 步，采 CUDA/NCCL 时间线及 NIC 计数器并复用本文门槛。若每步 50–150 ms、每种拓扑另留 30 分钟做校准筛选，两个拓扑合计约 2.8–4.4 GPU 小时；这是后续预算假设。长期收敛需另行设置任务与训练预算。
