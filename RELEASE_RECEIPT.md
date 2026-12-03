# 第 14 题发布回执 / Publication receipt

北京时间 2026-12-03，梁家聪（Jiacong Liang）的独立研究报告与软件复现包已公开。两版 IEEEtran 论文和原始研究材料同属一个版本。DOI 的资源类型为 Software。

| 项目 | 已核验的值 |
|---|---|
| GitHub | [111jc/14-jitter-buckets](https://github.com/111jc/14-jitter-buckets) |
| Release 与时间 | [v1.0.0](https://github.com/111jc/14-jitter-buckets/releases/tag/v1.0.0)，2026-12-03 15:59:58（UTC+08:00） |
| Release 的确切提交 | [b53135773b704cea309e4f15c5a1a911035409c7](https://github.com/111jc/14-jitter-buckets/commit/b53135773b704cea309e4f15c5a1a911035409c7) |
| 附注标签对象 | `0cd0809a002e0901550a5e4b169ecb4322fe40f7`，解析后指向上列提交 |
| Zenodo 正式站记录 | [24773520](https://zenodo.org/records/24773520)，引用元数据为梁家聪、`v1.0.0`、2026-12-03、MIT |
| 本版软件复现包 DOI | [10.5281/zenodo.24773520](https://doi.org/10.5281/zenodo.24773520)，已解析至上述公开记录 |
| 文件清单 | [v1.0.0/SHA256SUMS](https://github.com/111jc/14-jitter-buckets/blob/v1.0.0/SHA256SUMS)，SHA-256 `059150e04cd1a7834b30b64127a143c4cd1a86789be22d289874d3a6bfba02be` |
| GitHub 附件 ZIP SHA-256 | `1716cdf137dc0c01c1bdc445ea194f7cd9765d1f08d6994c95c2d4f0b9235c7b` |
| Zenodo 下载 ZIP SHA-256 | `94e7ceef918f3c493764db9cc69ef67a80775a08f4533b003212c8df80a4cdcd` |

启用本题仓库的 Zenodo 自动归档后，才创建公开 Release。官方站为这一标签生成软件记录。Zenodo 版与 GitHub 附件使用各自的 ZIP 容器。归档内的 234 个文件逐项匹配清单，清单本身也按字节匹配。Zenodo ZIP 注释中的 Git SHA 等于核准的提交。公开 Release 的两个 PDF、ZIP 和 SHA-256 清单四个附件均已从 GitHub 下载并比对。

| 论文 | 已发布文件的 SHA-256 |
|---|---|
| [中文 PDF](https://github.com/111jc/14-jitter-buckets/releases/download/v1.0.0/zh.pdf) | `aa82b4242a6c96bb0e5d24c8f3cf0a25ef4e910dfadb1874c6e8c17f57d0b02e` |
| [English PDF](https://github.com/111jc/14-jitter-buckets/releases/download/v1.0.0/en.pdf) | `77d753ddf62747f0ee877fa694a47983ca7d32a004d4e5c5c84c5cb9bab631b2` |

从 Zenodo 下载并解压后，`python scripts/reproduce.py` 核验 137 项原始输入并重新生成 18 项结果文件。由下载版本的两份 LaTeX 重新编译所得 PDF 与归档 SHA-256 完全一致。Lean 4.19.0 的 `lake build` 及关键命题公理检查均通过。代码与证明为 MIT，论文、原创图表和记录为 CC BY 4.0。授权范围、审查过程和结论适用条件随标签归档。[许可范围](https://github.com/111jc/14-jitter-buckets/blob/v1.0.0/NOTICE.md) · [终审](https://github.com/111jc/14-jitter-buckets/blob/v1.0.0/AUDIT.md)
