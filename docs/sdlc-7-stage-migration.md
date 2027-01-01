---
owner: process-owner
scope: "Process design: 7-stage SDLC migration mapping and impact checklist"
status: active
updated: "2026-12-31"
---

# 7 段 SDLC 迁移映射与影响清单

> 状态：已在 `deepseek-harness/sdlc-7-stage-redesign` 中执行。本文件保留旧 01–08 到新 01–07 的映射、影响面与执行记录；历史 phase 计划、验证与发布记录不回写新编号。

## 已确认的边界

- 默认 7 段，可按风险裁剪：本地个人项目通常走到新 04 的受控合入与 main 验证后结束；只有真实目标环境交付才进入新 05，之后按新 06→07 做运行与改进。
- 低风险 solo 变更的独立评审可由新上下文的 Agent 承担，须记录“非作者、独立上下文、非人类批准、范围与局限”；高风险仍须真人或相应专业角色。
- BiucingCLI 只定位为工程初始化与规范工具，不是 SDLC 流程引擎；需求、阶段状态、批准和通用证据契约不写进 BiucingCLI。
- 阶段编号只做文档与导航标识；工具和证据包不使用 stage 字段。

## 旧 01–08 到新 01–07 的映射

| 新阶段 | 名称 | 旧阶段 | SKILL 数 | slug（已执行） | 主交付 |
| --- | --- | --- | ---: | --- | --- |
| 01 | 需求与机会 | 01 + 02 | 6 | `01-requirements-and-opportunity` | 机会与需求简报、实际决定 |
| 02 | 方案与计划 | 03 | 6 | `02-solution-and-planning` | 方案决策、验证矩阵规划、计划、开发批准 |
| 03 | 开发与自测 | 04 | 19 | `03-implementation-and-self-test` | 实现、自测证据、变更交接 |
| 04 | 集成验证 | 05 | 22 | `04-integration-validation` | 独立验证、受控合入、main 端到端与交接 |
| 05 | 发布与变更 | 06 | 8 | `05-release-and-change-management` | 候选、授权、批次观察、收口 |
| 06 | 运行与支持 | 07 | 5 | `06-operations-and-support` | 运行、健康、事件、支持与交接 |
| 07 | 度量与复盘 | 08 | 5 | `07-measurement-and-retrospective` | 效果、复盘、行动、规则与模板演进 |

SKILL 名称保持不变，共 71 个；只调整所属阶段目录与 `scope` 等阶段引用。

## 01 合并方案

- 原阶段 01 与阶段 02（旧文件 `01-demand-and-opportunity.md`、`02-refinement-and-initiation.md`，保留在 git 历史）合并为一个“需求与机会”阶段：一个主记录、一次退出决定“进入方案设计 / 补充信息 / 暂缓 / 关闭”。
- 合并后的六项出口检查：①问题与来源证据；②期望结果、投入理由与观察方法；③范围与非目标；④可判定验收与必要 NFR；⑤风险、依赖和关键未知；⑥实际进入方案设计的决定。
- 状态：待补充 / 验证中 / 待决定 / 进入方案设计 / 延后 / 关闭；未获投入的候选按待决定或延后保留复查条件，不单设候选池或阻塞状态。取消原“批准澄清投入”的中间决定。
- 六项 SKILL：`opportunity-intake`、`problem-framing`、`requirements-refinement`、`change-risk-assessment`、`delivery-scope-alignment`、`opportunity-prioritization`（后两项及排序按触发使用）。
- 模板合并：`opportunity-record` + `requirements-risk-package` → `opportunity-requirements-brief`（中文名“机会与需求简报”）；保留统一追溯字段，吸收验收/NFR、风险/依赖/未知与决定；英文配对。旧模板文件已移除，历史保留在 git。
- 保留 `verification-matrix` 作为新 02–04 的规划/执行桥梁；各模板 `lifecycle_stages` 按上表映射重编号。

## 影响清单

### 规则与目录

- `docs/workflows/`：8 份→7 份；合并 01/02，旧 03–08 依次前移。旧 01/02 路径已删除，历史保留在 git；历史文档中的本地链接改指新文件。
- `skills/01`–`skills/08` 的阶段目录、`scope` 元数据和路由需要迁移：01 收 6 个，02 收 6 个，03 收 19 个，04 收 22 个，05 收 8 个，06 收 5 个，07 收 5 个。
- `docs/software-development-lifecycle.md` 的端到端流程图、阶段表、门禁说明和全部阶段引用。
- `README.md`、`skills/README.md`、`docs/workflows/` 导航、`docs/exercises/`、`templates/delivery/README.md` 及所有跨文档相对链接。
- `docs/harness-requirements.md` 的规定落实矩阵说明和 `docs/harness-requirements.json` 的来源范围、行号绑定和 retired→replacement 关系。
- 历史 phase 计划、验证与 release 记录不回写新编号；只新增本迁移说明，保留当时事实。
- 当前规则与导航中的“八阶段”/阶段编号表述已迁移为七阶段；历史 phase 计划、验证、release 记录与演练历史保留当时编号与文件名，仅修正指向迁移后文件的本地链接。

### 模板

- `templates/delivery/opportunity-record.md` 与 `requirements-risk-package.md` 合并为一份双语模板 `opportunity-requirements-brief.md`；旧模板已移除，历史保留在 git。
- `templates/delivery/*.md` 与 `templates/documentation/*.md` 的 `lifecycle_stages` 迁移：`[1]` 与 `[2]` → 新 `[1]`；`[3]` → `[2]`；`[3,4,5]` → `[2,3,4]`；`[4,5,6]` → `[3,4,5]`；`[4,5]` → `[3,4]`；`[6]` → `[5]`；`[7]` → `[6]`；`[8]` → `[7]`。
- 双语 README 导航、交付模板导航、文档模板、演练案例和 10 组交付模板的计数。
- 需同步 `templates/*` 中所有阶段链接与交付追溯字段示例。

### 机器检查、演练与图

- `scripts/check_repository.py` 的 `PHASES`、`WORKFLOW_DELIVERY_TEMPLATES`、阶段路径结构和相关断言；相关 unittest。`verification_plan` 的 `node` 枚举由阶段号改为 `quality_gate` 的节点名（`local`、`review`、`merge`、`integration` 等），不再在代码里绑定阶段编号。
- `scripts/requirements_check.py` 的 `CORE_SOURCES`/`source_paths` 与 catalog：需求 ID 由 path + section + text 决定，路径或正文变化会改写大量 ID；必须显式 retired 与 replacement，不能自动删除。当前 catalog 3417 requirements / 2832 retired / 162 sources（迁移及边界措辞修正后）。
- `docs/exercises/` 的阶段序号、场景夹具与演练文档；`docs/quality-gates.md`、`docs/project-boundaries.md` 等跨阶段规则。
- `docs/assets/harness-assets-overview.drawio` 的五页图和 PNG 已改为七阶段并重新导出，复核了合并后的布局与文字。

### BiucingCLI 接口（后续，不在规则迁移内）

- 不改 BiucingCLI 的模板生成和 CLI 接口为阶段流程服务；只在后续为生成项目补充工程规范入口/能力清单，由 SKILL 消费。
- 项目工程基线记录模板名、变体、BiucingCLI 版本；不记录 SDLC 阶段状态。

## 语义映射资产

本次旧 active requirement 到后继条款的逐条映射保存在 [七阶段需求语义映射资产](migrations/sdlc-7-stage/README.md)，其中旧阶段 01/02 workflow 与两份旧模板共 201 行使用人工语义映射，不以文本相似度代替规则判断。

## 执行记录

1. 完成本映射与影响清单并冻结命名（完成）。
2. 合并并重写阶段 01（原 01+02）的 workflow 正文与门禁（完成）。
3. 合并 `opportunity-record` 与 `requirements-risk-package` 模板，同步中英与导航（完成）。
4. 调整 SKILL 归属/元数据、workflow 文件路径与全部链接（完成）。
5. 更新 lifecycle 文档、导航、演练、diagram、tests 和 requirement catalog，跑全量检查与独立复核（完成）。
6. 另开变更处理 BiucingCLI 的规范入口（未开始）。
