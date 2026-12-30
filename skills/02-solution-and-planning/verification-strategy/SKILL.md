---
name: verification-strategy
metadata:
  owner: technical-lead
  scope: "Lifecycle phase 2: solution and planning"
  status: active
  review_by: "2027-02-26"
description: "将验收与风险映射到可执行验证，区分进入开发前必需证据和实施/集成/发布后续节点；适用于方案验证设计，不把计划当实际通过。"
---

# 验证策略

读取[阶段 02 workflow](../../../docs/workflows/02-solution-and-planning.md)，接收当前需求验收/NFR、方案/契约/迁移、风险/控制节点、现有测试能力、运行基线及故障模式。缺验收含义回01，不能由测试设计自行定义业务预期。

- 为每条验收和关键风险指定最小充分验证方式、预期判断、环境/数据/版本、实际责任人、执行节点和失败停止范围；按适用性覆盖主流程、边界、失败、权限、兼容、取消/恢复及迁移，不以数量/覆盖率替代正确性。
- 在单元、组件、集成、契约、端到端、性能、韧性、安全、人工验收和生产观测之间按风险选择，优先靠近故障来源；高风险保留独立验证/负例，迁移、兼容和恢复分别设计，遵循既有领域执行契约，不裁剪触发的必过项。
- 区分本节点必须取得的关键可行性/专业证据和后续实现、集成、发布才能执行的验证。前者未完成不放行受影响开发；后者有责任/节点/环境/判据/证据/失败动作，保持未执行。生产观测不能替代必需前置验证，缺环境不是不适用。
- 绑定支持矩阵、实际项目命令和通过阈值/有效定性判据；未知关键阈值回01确认，不编指标。替身和非代表性环境写明限制，mock/单次小样本不证明真实依赖/全量生产。

在同一[验证矩阵](../../../templates/delivery/verification-matrix.md)填写规划项及所需证据，已有实测引用原始结果/对象/版本/时间/局限，未执行不填通过。阶段 03执行并保存当前结果，阶段 04独立汇总；本技能不运行测试或给整体交付批准。需要编码预研则由方案技能按独立worktree规则执行，结果再回矩阵。

输出可执行映射、未覆盖/限制及解阻、自动化/人工边界、必需CI和各节点停止动作，交计划与评审；关键验证不可执行时补环境/受控预研或调整方案，不用“后续观察”消除阻塞。

## 机械计划检查

将验收/风险与验证项写成 JSON 计划（`schema_version: 1`；`requirements` 每项含 `id`、`kind`、`source`；`checks` 每项含 `id`、`covers`、`node`（`local`、`review`、`merge`、`integration`、`initiative`、`candidate`、`production`、`batch` 或 `closure`）、`scenario`、`method`、`environment`、`criterion`、`owner`、`evidence`、`failure_stop`），并运行：

```sh
.venv/bin/python -m scripts.verification_plan --root <repo> --plan <verification-plan.json>
```

成功时输出[共享证据契约](../../../scripts/evidence_contract.py)的 `verification-plan` 证据包，只核对计划结构、覆盖和引用：未覆盖为 `VERIFICATION_COVERAGE_MISSING`，引用不存在的要求为 `VERIFICATION_UNKNOWN_REQUIREMENT`。`status=passed` 不表示任何检查已执行或通过，也不替代验收取舍、阈值、实际验证和阶段 02评审；不能把规划项写成实测。
