# 查新与可证伪问题

检索截点为 2026-12-02。由题给的 DDP、MG-WFBP、Llama 3 出发，沿相关工作查 OF-WFBP、OASR-WFBP、DeFT 和异构训练中的 MRA，同时组合检索 gradient/tensor fusion、gradient readiness、jitter/variance、p95/quantile、bucket cap、distributed training。在核查的一手材料内，最接近同一可行域的是确定性层融合与启动成本模型。没有找到同时在相同逐步同步语义、固定顺序与预算下，用多轨迹端到端 p95 和就绪信息消融进行比较的实测结果。这个范围不足以断言文献上从无类似做法。

| 已有工作做了什么 | 本题改变或固定的变量 | 什么结果会推翻相应主张 |
|---|---|---|
| DDP 以桶为单位重叠反向和规约，跨 rank 同序执行 | 保留原生 reducer，只把固定 cap 换成逐桶 MiB 列表。默认与调优 cap 均实测 | 同样训练步墙钟下，开发集最优 cap 达到同等或更好 p95 |
| MG-WFBP、OF-WFBP、OASR-WFBP 按层计算和通信时长权衡合并 | 在共同的 512 个连续分割上，用完整校准轨迹的 p95 替代单条均值轨迹或逐轨迹均值 | 同信息、同候选预算的均值解选同一布局，或差距低于 2% |
| DeFT 可改变更新依赖。MRA 合并规约分散、分片更新和全收集 | 限制为每步完整同步、同一 all-reduce 原语与同步 SGD | 若需要改变同步语义或原语才能得到收益，本题所检验的静态分桶机制无法解释 |
| Llama 3 的系统报告涉及大规模训练、并行和通信 | 固定一个小型稠密数据并行图，验证机制与数值路径 | 从本机 Gloo 或可控回放推断大模型集群加速，需要新的跨机实测 |
| 通信服务和就绪时刻都可能有长尾 | 保持通信轨迹，将校准就绪时间替换为逐位置均值；另交叉组合两种抖动 | 只用就绪均值也选出同一布局，则就绪波动的增量信息不是该收益所必需的 |

## 一手材料与实现指纹

- Li 等的 DDP 论文为 PVLDB 13(12), 2020，arXiv:2006.15704v1。测试使用作者仓库的 **v2.11.0**，实际 wheel 报告提交 **70d99e998b4955e0049d13a98d77ae1b14db1f45**。固定版本可以核对自定义容量列表和重建行为。[原论文](https://www.vldb.org/pvldb/vol13/p3005-li.pdf) · [设计说明](https://docs.pytorch.org/docs/2.11/notes/ddp.html) · [Python 封装](https://github.com/pytorch/pytorch/blob/70d99e998b4955e0049d13a98d77ae1b14db1f45/torch/nn/parallel/distributed.py) · [原生规约器](https://github.com/pytorch/pytorch/blob/70d99e998b4955e0049d13a98d77ae1b14db1f45/torch/csrc/distributed/c10d/reducer.cpp)
- Shi、Chu、Li 的 MG-WFBP 为 2019 年预印本，v2 于 2021-01-17 修订，发表于 IEEE TPDS。作者仓库 HEAD 为 **5b8ad54a0f37bd1a18e91558e3b05c119da5868c**，其分布式基准仓库为 **30de09bc38a599d213f5568acf9efeb79505aa42**。本文自行实现均值模型的精确分割搜索，原作者集群与软件栈的性能数值只作为背景。[v2 原文](https://arxiv.org/abs/1912.09268v2) · [正式版](https://doi.org/10.1109/TPDS.2021.3052862) · [作者算法仓库](https://github.com/HKBU-HPML/MG-WFBP/tree/5b8ad54a0f37bd1a18e91558e3b05c119da5868c) · [作者基准仓库](https://github.com/HKBU-HPML/ddl-benchmarks/tree/30de09bc38a599d213f5568acf9efeb79505aa42)
- Gao 等的 OF-WFBP（Parallel Computing 118, 2023）及 Song 等的 OASR-WFBP（JPDC 196, 2025 年 2 月）均为直接相关的融合策略。使用期刊定稿；所核查一手页面未提供可锁定的作者实现提交。本文的穷举基线给出**本实验共同串行模型**内的确定性最优值；未复现作者系统或完整异构代价模型。[OF-WFBP](https://doi.org/10.1016/j.parco.2023.103053) · [OASR-WFBP](https://doi.org/10.1016/j.jpdc.2024.104997)
- Meng、Sun、Zhu 的 DeFT（FGCS 175, 2026 年 2 月）采用延迟更新等更大的调度空间。Wen 等（Aerospace 13(11), 2026-11-03）的 IDAT 和 MRA 还改变负载分配、通信原语和更新分工。这两项用于划定可比条件；所核查论文页未给出可锁定、与本实验同语义的实现提交。[DeFT](https://doi.org/10.1016/j.future.2025.108103) · [IDAT/MRA](https://www.mdpi.com/2226-4310/13/11/1021)
- Llama 3 使用 arXiv:2407.21783v3（2024-11-23；该版署名首位为 Aaron Grattafiori），作者配套模型仓库 HEAD 为 **0e0b8c519242d5833d8c11bffc1232b77ad7f301**。本实验无需该仓库、语料或权重。[v3 原文第 3.3 节](https://arxiv.org/html/2407.21783v3) · [模型仓库](https://github.com/meta-llama/llama-models/tree/0e0b8c519242d5833d8c11bffc1232b77ad7f301)
- 两版论文均使用 IEEEtran 的 conference 类及 IEEEtran BibTeX 样式。[IEEE 作者模板入口](https://conferences.ieeeauthorcenter.ieee.org/write-your-paper/authoring-tools-and-templates/)
