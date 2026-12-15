# Software Engineering Playbook

一套面向独立开发者和微型团队的软件研发资产：既提供可供人和 Agent 使用的研发方法，也把适合机械验证的部分落实为可版本化安装的 GitHub 生命周期自动化。

它解决三个相邻但不同的问题：怎样完成研发工作、怎样在 GitHub 上守住生命周期门禁，以及怎样把这些自动化安全地安装到其他仓库。它不会自动发布正式 Release、部署或回滚，不会批准高风险变更，也不会把安全、隐私或取证敏感内容写入普通 GitHub 记录。

## 从这里开始

| 你的目标 | 入口 | 会发生什么 |
| --- | --- | --- |
| 使用研发方法、SKILL、模板或演练 | [研发全流程](docs/software-development-lifecycle.md) | 读取并应用第一层知识资产；不会执行 GitHub 写操作 |
| 用图查看整体流程与资产全景 | [Harness 资产全景图](docs/assets/harness-assets-overview.drawio)（[PNG 预览](docs/assets/harness-assets-overview.png)） | 五页 draw.io：八阶段与三层边界、阶段门禁 / SKILL 路由、跨项目采用、GitHub 自动化、资产地图；图用于导航，规则以源文件为准 |
| 在其他仓库采用 GitHub 生命周期能力 | [10 分钟快速开始](docs/getting-started.md) | 按 profile 安装第二层，并用第三层 dry-run、诊断和显式引导 |
| 从旧自动化版本安全升级 | [升级指南](UPGRADING.md) | 比较固定的新旧包，只自动更新未经本地修改的托管文件 |
| 判断版本、profile 或 adapter 是否适用 | [版本兼容矩阵](docs/version-compatibility.md) | 查看已发布版本的 manifest、安装和升级能力 |
| 了解各版本变化 | [变更日志](CHANGELOG.md) | 查看已发布版本与当前未发布变化 |
| 盘点规范执行与证据缺口 | [规范落实矩阵](docs/harness-requirements.md) | 查看来源、执行映射和缺口；不代表目标项目已采用 |
| 核验独立评审与实际 CI 来源 | [证据与可信来源](docs/evidence-trust.md) | 受信维护者接入及能力边界 |
| 需要判断检查失败、条件结论或例外是否允许推进 | [质量门禁与例外](docs/quality-gates.md) | 节点决策与不可豁免边界 |
| 验证目标项目采用与加载 | [采用与复验](docs/harness-adoption.md) | 固定知识来源、实际入口和命令；以独立任务及平台正反例验收 |
| 推进规范执行闭环 | [Harness P0 落实计划](docs/harness-p0-implementation-plan.md) | 查看四项 P0 的实施顺序、交付物与验收条件；计划不代表目标项目已生效 |
| 查看后端与 Web 的规范落实 | [Harness P1 实施计划](docs/harness-p1-implementation-plan.md) | 查看四包完成状态与分步验证；本轮覆盖合成项目和隔离本地渠道 |
| 优化需求与机会阶段 | [阶段 01 优化计划](docs/phase01-optimization-plan.md) | 查看四包实施、分步验证和验收场景；本地验证不代表目标项目已采用 |
| 优化澄清与立项阶段 | [阶段 02 优化计划](docs/phase02-optimization-plan.md) | 查看已确认设计、四包实施与验收条件；本地通过不代表项目已采用 |
| 阶段 02 验证 | [分步检查与独立试用](docs/phase02-validation.md) | 逐包证据、16 组原始场景与本地验收范围 |
| 优化方案与计划阶段 | [阶段 03 优化计划](docs/phase03-optimization-plan.md) | 已确认设计、预研worktree、四包实施与验收条件 |
| 阶段 03 验证 | [分步检查与独立预研试用](docs/phase03-validation.md) | 14组场景、实际worktree生命周期、证据及本地验收范围 |
| 优化开发与自测阶段 | [阶段 04 优化计划](docs/phase04-optimization-plan.md) | 已确认完成边界、四包实施及行为验收 |
| 阶段 04 验证 | [分步检查与独立自测试用](docs/phase04-validation.md) | 14组场景、隔离实测与证据范围 |
| 优化集成验证阶段 | [阶段 05 优化计划](docs/phase05-optimization-plan.md) | 合入前后端到端、独立评审、四包实施及收口 |
| 阶段 05 验证 | [分步检查与独立集成试用](docs/phase05-validation.md) | 20组场景、CLI真实链路、前后版本及失败处置证据 |

跨项目采用先选择安装范围，再选择语言适配方式：

- Profile：`governance` 只安装 PR/policy/ruleset，`incident` 安装安全入口与事故/复盘，`release` 安装通用 Draft Release，`full` 安装完整并集。
- Adapter：Python、Node、Swift、Go 使用内置本地检查与 Dependabot 生态；成熟项目使用 `external` 保留现有实现，或使用 `custom` 显式提供配置。
- 验证：所有写入默认 dry-run；安装 PR 必须真实产生 `validate` 与 `lifecycle-policy`，再运行只读 `doctor`，最后才按需显式执行 `bootstrap`。

版本入口：[`v1.3.0`](https://github.com/anzihenry/software-engineering/releases/tag/v1.3.0)（正式状态以GitHub Release为准），包含八阶段执行契约、双语交付模板和独立验证资产。[中英发布说明](docs/releases/v1.3.0.md)解释源码与自动化ZIP的分发区别；采用前查看[兼容矩阵](docs/version-compatibility.md)，仅使用固定tag、完整commit或已核验发布包。

使用 harness 的 GitHub 项目默认必须完成[仓库治理基线](docs/github-repository-defaults.md)：保护默认分支（新项目为 `main`）并开启 PR 合并后自动删除功能分支；首次采用自动路由到现有初始化技能，实际应用和验证后才算完成。

Git 项目的日常开发默认调用[Git 任务分支管理](skills/04-implementation-and-self-test/git-branch-management/SKILL.md)，遵循[分支开发与管理规范](docs/git-branch-workflow.md)：修改前进入任务分支，按当前 coding agent 命名，安全同步、恢复误提交并在合入后核对清理；规则已接入本仓库与目标项目入口模板及开发/集成技能。

## 三层能力边界

1. **研发知识与 SKILL**：定义如何完成研发工作，包括准则、阶段 workflow、SKILL、交付模板和演练；当前不会被跨项目安装器复制。
2. **GitHub 生命周期自动化**：把适合机械验证的规则落实为 PR、Release、Issue 和 Actions 编排；按 profile 安装，但不替代人工评审和生产 Go/No-Go。
3. **跨项目安装与治理工具**：通过确定性打包及 `install`、`upgrade`、`doctor`、`bootstrap` 分发、诊断和治理第二层，不重新制定风险或事故规则。

完整的责任、权限、分发和依赖约束见[项目三层边界](docs/project-boundaries.md)。三层使用同一仓库版本；CI、Dependabot、本地开发入口、综合自检和真实 canary 是横切的内部支持面，不作为第四个产品层，也不进入跨项目自动化包。

“准则、流程、技能、自动化”用于描述资产形态，不再作为与上述三层并列的项目分类。仓库首先维护流程基线，再依操作频率和风险优先级沉淀专题 workflow、SKILL 与自动化。

项目内 SKILL 按研发阶段组织，使用入口见 [SKILL 导航](skills/README.md)。

跨阶段交付物可从[生命周期交付物模板](templates/delivery/README.md)开始，使用统一追溯字段关联机会、需求、方案、验证、变更、发布、事件和复盘行动。

通过[端到端研发演练](docs/exercises/README.md)检验低、中、高风险变更能否实际走通八阶段门禁、证据和回流。

[GitHub 生命周期自动化](docs/github-lifecycle-automation.md)将 PR、发布、普通事故和复盘逐步固化为最小权限、可复制的原生编排，并提供跨项目安装、版本感知安全升级、只读诊断和显式仓库引导。

跨项目采用可选择 `governance`、`incident`、`release` 或默认的 `full` 安装 profile，让已有成熟流程的仓库只引入需要的 GitHub 能力；Python、Node、Swift、Go 和自定义 adapter 再把本地检查、Dependabot、稳定 `validate` check 与发布候选保留策略映射到项目自身实现。

内置 adapter 与 profile 的 16 个组合由[跨项目验收矩阵](docs/cross-project-acceptance.md)持续验证，覆盖安装、版本升级、幂等、YAML、adapter 执行入口、诊断、确定性打包和 `bootstrap` 计划边界；发布前再由[真实 GitHub canary](docs/github-canary-validation.md)验证 PR checks、runner 和仓库设置写入。

开发与验证阶段在生命周期主轴下进一步按移动端、Web 前端和后端划分领域 SKILL；移动端区分跨平台共享层与 iOS/Android/HarmonyOS 平台层，并通过独立 CLI 执行层调用三端官方工具链、管理测试目标和留存原始证据；Web 前端区分 UI/状态开发和功能/视觉/性能验证，后端区分 API/数据/异步开发和契约/一致性/性能/韧性/安全验证。跨领域工作仍由阶段通用 SKILL 编排，避免领域流程与统一质量门禁脱节。

集成验证与发布阶段默认适配独立开发者或微型团队使用 GitHub 的场景：PR、Actions、Environments、Deployments 和 Releases 分别承载合入门禁、确定性执行、环境控制、部署追踪与对外版本记录；平台套餐不支持的审批能力使用明确的人类决策记录替代，不虚构自动化保证。

项目文档治理见[项目文档规范](docs/documentation-standard.md)、[双语模板](templates/documentation/README.md)与[接入说明](docs/documentation-integration.md)。它们是面向目标项目的第一层 harness 资产，已接入入口、八阶段 workflow 与文档维护/独立验证 SKILL；目标项目检查器与 CI 模板已提供，实际平台门禁须由项目接入并验证。

Coding Agent 的跨项目语言约束见 [编码规范](docs/coding-standards.md)，当前覆盖 TypeScript 7、ArkTS、Python 3.14、Swift 6.4 及以上、Kotlin 2.4、Go 1.27、SQL、zsh 和 C++20。

workflow 与 SKILL 的所有者、适用范围、状态和定期复审规则见[内容治理](docs/content-governance.md)；过期内容由仓库自检阻止合入。

阶段06维护见[优化计划](docs/phase06-optimization-plan.md)和[验证报告](docs/phase06-validation.md)；发布的候选、授权、批次验证观察及运行接收以[发布流程](docs/workflows/06-release-and-change-management.md)为准。

阶段07维护见[优化计划](docs/phase07-optimization-plan.md)和[验证报告](docs/phase07-validation.md)，工作单元、责任/分诊、恢复和08接收以[运行与支持](docs/workflows/07-operations-and-support.md)为准。
- [阶段08优化计划](docs/phase08-optimization-plan.md)：工作单元、可信度量、复盘与行动效果闭环。[验证与证据](docs/phase08-validation.md)。

## 仓库自检

仓库使用 Python 3.14 执行确定性的结构与格式门禁，覆盖 YAML 解析、GitHub 自动化权限与固定 Action、SKILL frontmatter、workflow/SKILL 内容治理和复审期限、交付物模板及追溯契约、端到端演练覆盖、目录与名称一致性、站内相对链接、导航/workflow 覆盖以及 Markdown 基础格式。

日常开发优先使用[统一的本地开发入口](docs/local-development.md)：

```sh
./bin/playbook setup
./bin/playbook check
```

Dependabot 每周为 Python 开发依赖和固定 SHA 的 GitHub Actions 创建更新 PR；更新仍须通过相同门禁并由人类审查后合入。

```sh
python3 -m pip install --requirement requirements-dev.txt
ruff check scripts tests skills/05-integration-validation/github-actions-bootstrap/scripts
ruff format --check scripts tests skills/05-integration-validation/github-actions-bootstrap/scripts
python3 -m unittest discover --start-directory tests
python3 scripts/check_repository.py
```

Pull Request 和推送到 `main` 时，[Repository checks](.github/workflows/repository-checks.yml) workflow 会执行同一组检查。

文档规范第三阶段提供[目标项目机械门禁与 CI 接入](docs/documentation-tooling.md)，保留 harness 资产布局；使用项目仍须验证自己的可信评审来源与实际门禁。
