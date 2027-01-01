# SKILL 门禁文本收敛计划（后续重构，未开始）

本文只规划后续工作，不改变当前规则。权威门禁仍以各阶段 workflow 为准；本计划不构成对任何 SKILL、模板或演练的批准。

## 背景与问题

七阶段迁移的独立复核表明，同一门禁同时出现在 workflow、SKILL、模板、演练和 requirement catalog 中，容易产生语义漂移。阶段 01 合并后，六个 SKILL 曾因保留旧两阶段措辞而阻塞交付；这类问题不能仅由链接/哈希检查预防。

当前已核对的重复面包括：`delivery-scope-alignment` 和 `problem-framing` 仍复述阶段 01 六项门禁/状态；`change-handoff-preparation`、`pull-request-review`、`release-closure` 等仍包含与 workflow 相同的数量化门禁短语。阶段 01 各 SKILL 已有 workflow 链接，但链接存在本身不能保证语义同步。

## 目标与非目标

- 让 workflow 继续作为门禁、状态和授权的唯一规则来源；SKILL 只保留触发条件、执行步骤、领域判断、输出和停止条件。
- 让模板保留可填写字段和最小示例，演练保留场景注入与判定，不把重复的规则正文当作各自独立门禁。
- 不追求机械删除所有重复句，不降低高风险、授权、证据、双语或独立性要求，不把“更薄”理解为“更少约束”。
- 不改写历史 phase 计划、验证报告、release 记录和演练证据。

## 分阶段实施

1. **试点：阶段 01。** 逐项比较六 SKILL 与合并后 workflow；将门禁复述改为章节引用，保留各技能实际决策、最小补证、交接和停止动作。重点保留投入理由、风险加严、依赖/未知和一人兼任边界。
2. **推广：开发与集成。** 对实现、自测、交接、PR 评审和合入就绪 SKILL 做同样处理，只移除确属 workflow 重复的规则正文，不删除领域特有的验证矩阵、工具调用和失败停止条件。
3. **交付与运行。** 检查发布、运行支持、度量复盘 SKILL 和对应模板，区分模板填写提示与规则定义；必要时把数量化门禁改为 workflow 锚点。
4. **防回流。** 评估是否增加轻量内容检查，例如对已标记为唯一来源的段落禁止在 SKILL 中整段复制；在证明误报可控前不加入机械门禁。

## 每一步的验收

- 对照旧、新 SKILL 逐项列出删除的规则文本及其 workflow 承接位置；无法定位的不得删除。
- 更新 `harness-requirements.json` 的来源 SHA、行号、text_sha256 和 retired→replacement，人工复核语义映射，不只依赖结构检查。
- 运行相关演练或代表性场景，确认 Agent 仍能做出相同的高风险阻塞、补充信息和授权决定。
- 运行 `requirements_check.py`、`check_repository.py` 和全量 `playbook check`，并由非作者独立评审核对语义与证据边界。

## 当前状态

尚未开始重构。下一步若启动，先只做阶段 01 的一个小切片，不直接批量改写 71 个 SKILL。相关旧条款的追溯位置见[七阶段需求语义映射资产](README.md)与 [requirements-mapping.json](requirements-mapping.json)。
