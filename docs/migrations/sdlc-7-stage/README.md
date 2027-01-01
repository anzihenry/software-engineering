# 七阶段 SDLC 需求语义映射资产

本目录保存七阶段迁移的可复用追溯数据，不定义新的研发规则，也不是 `requirements_check.py` 或仓库自检的输入。规则仍以 [研发全流程](../../software-development-lifecycle.md) 与各阶段 workflow 为准。

## 文件

- [requirements-mapping.json](requirements-mapping.json)：迁移前 active requirement 到后继条款的逐条映射。
- [skill-consolidation-plan.md](skill-consolidation-plan.md)：后续将 SKILL 中重复门禁文本收敛为 workflow 引用的分阶段计划；尚未开始重构。
- 迁移背景与影响清单：[7 段 SDLC 迁移映射与影响清单](../../sdlc-7-stage-migration.md)。

## 数据口径

- `source_commit`：映射前的规则快照 `9c13cb5`（其 catalog 为 3479 active / 643 retired）。
- `migration_commit`：七阶段迁移快照 `f3e4bb9`；本文件生成时还包含边界措辞修正 `efa070c` 的当前 catalog 绑定。
- 每条 entry 保存旧 `id/source/line/section/summary`、`mapping_kind` 和 `replacements`。replacement 指向当前 active requirement 的 ID、来源、行号、章节和摘要。
- `mapping_kind=curated`：旧阶段 01/02 workflow 与两份旧模板共 201 行的人工语义映射。这里不能用文本相似度替代规则判断。
- `mapping_kind=text-preserved`：路径与正文摘要哈希未变，ID 保持有效（1290 条）。
- `mapping_kind=nearest-text`：因路径、阶段编号或措辞变化而生成新 ID，按同文件最近文本承接（1988 条）。这些条目仍需在具体规则变更时由责任人核对语义，不把映射当作普遍内容批准。

## 使用方式

后续重排阶段或改写规则时，先按旧 ID 查 replacements，核对旧条款约束是否仍由后继条款覆盖；新增、拆分或放宽约束必须给出实际决定，不能仅改映射制造连续性。检索可定位到旧文件和行号，再到当前 workflow/SKILL/模板阅读完整原文；摘要最多 160 字，不能代替原文。

典型用法：

1. 在旧阶段 01/02 的规则评审中定位原 ID，沿 replacement 找到新六项门禁、六状态和主记录。
2. 对目录或链接迁移做差异审计时，用 source/line 双向定位旧、新条款。
3. 发现 replacement 不再适用时，新建规范修订与 retired→replacement，并在本目录或其他迁移目录新增一份带独立来源快照的映射，不回写本文件冒充当时事实。

## 验证与限制

- 生成时 `.venv/bin/python scripts/requirements_check.py` 通过：来源 SHA、行号、text_sha256、retired→replacement 和执行资产路径一致，无悬空 replacement。
- 人工复核曾重点检查投入理由、负责人/有权决策人、小团队一人兼任、候选池/阻塞状态、NFR 和未知项的承接，最终独立复核通过 `f3e4bb9`。
- 本资产只记录本次迁移，不证明目标项目已经采用七段流程，不认证演练结果，也不替代每次规则修改所需的新评审。历史映射不可作为永久授权。
