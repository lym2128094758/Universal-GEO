# GEO-VERIFY-001 独立核验

WP13 在 OFFLINE_RESEARCH 使用已从对象存储重新核对的原文、候选及血缘。发生正式冻结或补丁完整性违规时，传递硬阻断事实；语义分析不读取生成器的安全结论、Patch 事实标签和 R3 词典。结果写入既有不可变 verification_audits JSON，并按已有项目和租户 RLS 提供同一个回执的回放。Shadow 状态不影响正式核验与发布资格。规划研究可用 require_independent 包装原验证器，原审核未通过仍保持原决定，独立复核和硬阻断会阻止转移。

| 证据 | 处理 |
| --- | --- |
| UTF-8 声明 | 独立扫描，保留精确字节。相同命题可能有多份源跨度 |
| 跨段时间与范围 | 绑定相邻明确集合指代和同主体修订。歧义复合更新要求复核 |
| 授权 | 接口可接受独立的已授权证据，截止时点验证有效期。WP13 本轮只使用留存原文，正式事实门禁继续单独运行 |
| 独立 NLI | 可替换接口，结果只影响复核分类。模型不得覆盖硬阻断 |
| 当前缺口 | 分离条件合成、多跳合取、表格列语义、同名实体、自由释义和证据/事实授权回执正式串联仍需后续开发 |

Phase12-R1 §2–3、Phase11D 卷 2、6–8 分别提供原子命题、闭卷核验、跨段级联和引用边界。模型验收需独立校验 revision、许可证、中文对抗集、端侧资源、最大序列长度和置信度校准。

## 独立复核补充

规划验收入口为 `scripts/replay_geo_verify001_planning.py`。调用方固定原文
字节，依据状态刷新可信授权快照，再把 `require_independent` 接到隔离
`Ports.verify`。各轮回执包含状态哈希和判定原因。缺失固定原文、撤权
和模型故障均无法产生已验证的新状态。未解析的单独更正句被删时会产生带
原文区间的复核项。确定性授权拒绝保留原裁决优先级。

本地 NLI 入口为 `scripts/smoke_geo_verify001_nli.py`。在单独环境准备
PyTorch、Transformers、SentencePiece 和已授权的本地 safetensors 快照，
然后传入模型目录、输出路径和可选的 `--device cuda:0`。加载器禁止远程
模型代码及联网拉取，验证配置标签映射，超长句对返回 UNKNOWN。它在本轮
保持可选，离线模型尚未跑通，正式 WP13 流程仍保持原路径。

`scripts/profile_geo_verify001.py` 在新进程中记录 CPU 时间、Python 分配
峰值及 Windows 进程工作集峰值。`scripts/score_geo_verify001_review.py`
接收两份各含 id 和 label 的 JSON 标注，计算 Cohen's kappa 及争议样本清单。
