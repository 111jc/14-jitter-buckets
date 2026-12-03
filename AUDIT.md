# 第 14 题科研终审

2026-12-03。审查对象是梁家聪（Jiacong Liang）的独立中英文技术报告 *Do Gradient-Readiness Tails Help Choose Communication Buckets?* 及其软件复现材料。本文档记录发布前的计算复核，同行评审状态为未经期刊或会议评审。题目、发布范围和署名来自作者指示，Codex 参与设计、实现、证明、实验、分析、写作和本次核查。

## 主张与证据

表中“初测”指 12 月 2 日封存的原始实验。性能判据逐域应用。相对 p95 节省的分母是相应基线，正值表示本法耗时较短。所有百分数先用未取整的数据计算。

| 主张 | 对照或必要假设 | 原始证据 | 复算入口或定理 | 复核结果及修订 |
|---|---|---|---|---|
| 搜索覆盖该图的全部连续非空分割 | 十个固定顺序、同为 1 MiB 的稠密梯度，九处可能切分 | [实际图](data/graph.json)、[全部开发候选](results/dev-candidates.csv) | `scripts/check_selection.py`、`tests/test_replay.py` | 每域/负载 512 种，共重算 3,072 行候选分数。最优性只针对给定候选空间及校准目标 |
| 基线及留出集与初测前冻结记录相符 | 搜索、实机筛选和测试的种子互异；两臂在块内有意配对 | [冻结快照](configs/frozen.json)、[主判据](configs/protocol.json)、[实机开发筛选](results/screen.json) | `scripts/check_selection.py` | 重建所有开发输入、布局与主基线。冻结文件 SHA-256 为 `3f3076eb6e268d7bdcf06ccb309e391e4e18970be3610e87cadd98168ca3e66f`。它是测试前的本地快照，没有公开预注册时间戳 |
| 突发回放收益为 4.11% | 开发集选定的 5 MiB 固定容量；同一批独立生成的轨迹 | [留出轨迹](data/simulation-test/)、[逐块值](results/blocks.csv) | `src/evaluate.py`，式（1）至（2） | 5.74652 → 5.51050 ms，节省 0.23602 ms，95% 区间 4.04%–4.17%。中位数相同，吞吐增加 0.51%，通过预设三项门槛 |
| “收益大小”取决于比较预算 | 控制相同校准信息、候选数或最终桶数 | [全基线表](results/methods.csv)、[配对区间](results/paired.csv) | `src/replay.py` 中 `choose` 和上项命令 | 比普通均值模型 p95 低 4.63%，但中位步时高 6.50%、吞吐低 4.71%。同比桶数的均值解仅赢 0.91% [0.85,0.97]，未达 2% 门槛。保留全部方向 |
| 两臂均值配平但尾部不同 | 相同背景样本和事件位置，每十步精确一个就绪事件和一个独立排布的通信事件 | [逐位置残差](results/matched-means.json)、[生成器](src/replay.py) | `scripts/mechanism.py`、单元测试 | 两 rank 各张量、跨 rank 最大就绪与各载荷服务均值最大偏差低于 2.1×10⁻¹⁴ ms。低抖动仍有小幅扰动，终稿据此明确交叉实验条件 |
| 记录就绪波动未改变该回放布局 | 固定突发组布局的交叉移植；另把开发就绪剖面替换为逐位置均值，再从头搜 512 组 | [交叉试验](results/mechanism.csv)、[信息消融](results/readiness-ablation.json) | `scripts/mechanism.py` | 就绪低/通信突发时相对固定桶赢 4.56%，就绪突发/通信低时差零。信息消融两次都选 1+4+5。终稿明确保留了平均就绪剖面及逐步通信、步尾代价。这是对本生成器的探索性解释 |
| 零抖动、带宽主导和小型反例 | 相同串行服务模型，分别使用自己的锁定基线 | [回放结果](results/evidence.json)、[两张量真值与后缀式差分](tests/test_replay.py) | `python -m unittest discover -s tests -v` | 零抖动和带宽主导对照均为 0% 节省。两张量例拆桶将 p95 从 6.5 降至 6.0 ms，平均从 2.0 升至 2.4 ms。可出现纯就绪尾部效应，但会损失吞吐 |
| 原生默认、显式 cap 与非均匀桶确按预期执行 | 同一 FP32 反向图、同步 SGD 和 Gloo backend；热身后比较 | [探测和两 rank 原始数据](data/hardware/)、[图](data/graph.json) | `scripts/validate_backend.py` | 默认桶为 1+9，显式 25 MiB 为单桶。均值和联合方法都是 4+6，实机调出的 cap 为 6+4。相同原生调用共享测量，不把别名当重复样本 |
| 初测突发墙钟比基线慢 8.07% | 12 块各 80 步，每步整批 64；先求块 p95，再对块等权 | [原始 rank 0](data/hardware/test-r0.jsonl.gz)、[原始 rank 1](data/hardware/test-r1.jsonl.gz) | `src/evaluate.py` 与独立实现 `scripts/retest.py`，式（3） | 105.26 对 97.39 ms，慢 8.07% [3.61,12.72]，吞吐低 7.25%；低抖动 p95 差的区间跨零。只与默认桶比较会得到 20.21% 的表面节省 |
| 同机另一时段的实测没有确认稳定增益 | 锁定全部布局，复用种子、顺序及 12×80 步，按采集分别估计 | [复测 rank 0](audit/rerun/test-r0.jsonl.gz)、[复测 rank 1](audit/rerun/test-r1.jsonl.gz)、[结果](audit/retest-results.json) | `src/hardware.py test --out audit/rerun`，`scripts/retest.py` | 突发 p95 为 114.77 对 117.45 ms，相对本法耗时变化 −2.28% [−10.59,5.97]，方向与初测相反且跨零。低抖动为 141.28 对 116.70 ms，变化 +21.06% [8.01,41.50]。终稿保留两次采集，收窄为无可重复的增益证据 |
| 端到端与暴露/重叠、带宽、一次性代价分开 | 单机同一 QPC 时基，从两 rank 最早起步至最晚结束；预生成输入和步前 barrier 在窗外 | [逐步事件](data/hardware/)、[成本](results/costs.json)、[载荷探测](results/gloo-service.csv) | `src/measure.py` 与 `scripts/paper_data.py` | 初测突发暴露 p95 为 86.04 vs 77.46 ms。重叠是有在途请求的时段，非网卡忙时。10 MiB 有效载荷速率约 0.167 GB/s。时间线回放和 Gloo 墙钟分别报告 |
| 不确定性及比较公平性 | 24 个模拟块、12 个实机块，10,000 次整块配对百分位重采样；不把 step 当独立重复 | [判据](configs/protocol.json)、[块与比较](results/paired.csv)、[筛选](results/screen.json) | `src/evaluate.py`、`scripts/retest.py` | 实机固定桶有 11 个直接墙钟备选，联合方法从轨迹选布局。终稿补明这种调参优势及同轨迹预算的均值控制。区间逐项给出，不传播基线选择、跨机器或跨日不确定性 |
| 有序分桶保留每个参数的位置与出现次数 | `splitChecked ks xs = some bs`；每个 ID 恰一次另假设 `xs.count p = 1`。真实 rank 需同一有序 ID 与桶宽 | [Lean 文件](proof/Partition.lean)、[干净构建](audit/lean-build.log)、[公理](audit/lean-axioms.log) | `ordered_coverage`、`exact_sizes`、`each_once` | Lean 4.19.0，无外部 Lake 包。干净构建通过，公理依次为 [propext]、[propext, Quot.sound]、[propext]。扫描证明无 sorry、admit 或自设公理。Lean 没有证明后端通信时间或数值误差 |
| 后端规约与绑定实际参数正确 | rank、参数、张量偏移均编码；真实梯度与拼接全局批量参考比较 | [初测数值记录](results/correctness.json)、[复测原始探测](audit/rerun/) | `src/hardware.py probe`、`tests/check_lean.py`、`scripts/validate_backend.py` | 512 种布局每 rank 2,816 次实际 Gloo SUM，逐元素核对和与平均。另两种原生 DDP 布局各七步，检查每个梯度和更新权重。Lean/Python 在 63 个合法和 24 个非法案例上相符 |
| 文献、贡献与外推范围 | 只比较相同完整同步及固定顺序的可行域 | [一手材料与作者实现](SOURCES.md)、[出版元数据核对](audit/publication-sources.json)、[共享 bib](paper/references.bib) | 核查题给三项一手材料、DDP 原论文和正式版本 DOI | MG-WFBP 式基线为本项目的均值目标精确搜索。已区分 OF-WFBP、OASR-WFBP、DeFT 和 MRA 的不同操作空间。贡献定位为归因对照、同图测量和复现验证。未发现可支持“首创”、跨机加速或收敛提升的证据 |

## 执行与发布边界

独立 Python 3.13.13 venv 关闭用户 site-packages，按 [完整锁定清单](requirements-lock.txt) 安装 PyTorch 2.11.0 CPU、NumPy 2.5.4 及全部传递依赖。原始归档逐文件校验、96 个模拟测试数组包、全部候选重新评分、两 rank 逐步重算及 15 个原始派生产物在干净环境中通过。[运行记录](audit/original-reproduce.log)

初测与复测分别记录。复测使用同一机器、冻结布局、相同样本、延迟种子和方法顺序。它检验不同采集时段的重复性；两次采集共享种子，统计区间不合并。两次都没有更换模型或重新定义成功门槛。发布材料保留两组计时及对所有方法不利或为零的比较。真实双 GPU、跨节点 NIC、混合精度、大型 Transformer 及达标训练时间留待设备和任务具备后再测。

正式署名为梁家聪（Jiacong Liang），双方语言稿、引用文件和 Zenodo 软件描述一致。原始数值与测试前冻结文件按字节保留。公开控制台日志仅移除主机名和临时端口，原件与公开版摘要见 [脱敏记录](audit/console-redactions.json)。虚拟环境、第三方二进制、旧匿名包、绝对路径编译日志和本机缓存均不进入标签。许可分工见 [NOTICE](NOTICE.md)。

同一版本的两版 IEEEtran PDF 各四页，逐页核查双栏、中文字体、图和表、引用及两种语言的主张。共用公式 3 条、表 4 张、图 1 幅、参考文献 8 条。构建比较编号与引用顺序，提取文本交叉核对 16 项数字。页图检查记录和 PDF 摘要在 [PDF 核验记录](logs/pdf-visual-check.json)。所有初测与复测数据、生成器、18 项结果和共享排版数据可由同一条 `python scripts/reproduce.py` 复算。[干净环境清单](audit/clean-environment.json) · [运行日志](audit/release-reproduce.log)

**科研终审通过。** 此版本可作为独立技术报告和复现软件引用。性能结论限于此生成器和单机双 CPU 进程。与实机均值对照等布局、消融结果和采集间差异共同支持该范围。
