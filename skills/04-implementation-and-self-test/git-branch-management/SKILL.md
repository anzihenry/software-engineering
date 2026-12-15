---
name: git-branch-management
metadata:
  owner: implementation-lead
  scope: "Lifecycle phase 4: task branch preparation, synchronization, recovery and cleanup"
  status: active
  review_by: "2027-02-26"
description: "为 Git 项目的代码、文档或配置修改准备和复用任务分支，处理分支同步、默认分支误提交恢复及 PR 合入后的安全清理；不配置远端保护规则或判断 PR 可合入性。"
---

# Git 任务分支管理

将任务修改留在可独立评审的功能分支，保护其他任务的工作。开发入口在修改前调用本技能；提交、推送、同步、误提交恢复或合入后清理时按实际操作再次使用，不因加载技能自动获得推送、删除或 PR 合并权限。

## 依据与输入

先读取项目入口和[分支规范](../../../docs/git-branch-workflow.md)，以用户要求、项目具体规则及现有授权为准。确认目标仓库、任务归属、当前 coding agent、实际默认分支、工作区/worktree 状态、remote/upstream；清理时还需 PR 状态及精确 head。独立分发时须同时提供固定规范或项目等价副本；依据缺失时报告缺口。

## 机械预检

准备、同步或恢复前可运行只读预检（在完整 harness checkout 中）：

```sh
.venv/bin/python -m scripts.branch_preflight --root <目标仓库> --default-branch <实际默认分支>
```

成功运行时输出遵循[共享证据契约](../../../scripts/evidence_contract.py)（非 Git 目录等使用错误只输出错误 JSON，退出 2）。`status` 只说明预检是否发现 blockers，不授予写权限。阻断码：`ON_DEFAULT_BRANCH`、`HEAD_DETACHED`、`DEFAULT_BRANCH_UNKNOWN`、`GIT_OPERATION_IN_PROGRESS`、`BRANCH_IN_MULTIPLE_WORKTREES`、`GIT_STATUS_UNAVAILABLE`、`GIT_OPERATION_STATE_UNKNOWN`、`GIT_WORKTREE_LIST_FAILED`；加 `--require-clean` 时 `WORKTREE_DIRTY` 亦为阻断码。未要求 clean 时 `WORKTREE_DIRTY`、`NO_UPSTREAM`、`UPSTREAM_BEHIND` 是 warnings，须先确认未提交工作归属并处理同步。脚本不执行 fetch、创建/删除/恢复分支或 push；有 blocker 时不得继续当前操作。

## 按操作选择流程

- **准备任务分支**：读取状态并 fetch，检查已有对应任务分支及其他 worktree。已有任务分支复用；否则从最新远端默认分支创建 `<当前 agent>/<英文小写连字符任务名>`，如 `codex/...` 或 `deepseek-harness/...`。一个分支对应一个可独立评审任务，更换 Agent 不重命名；用户/项目指定名称优先。默认及其他受保护分支不承载任务修改或新提交。无关未提交工作先确认归属，不自动丢弃、stash、暂存或搬移；无法确认基线时报告缺口。
- **提交或推送**：将请求解释为针对当前任务功能分支，核对暂存范围、remote、分支及 upstream，不夹带其他任务内容或推送其他分支。若任务修改误落在基线，先进入恢复流程。
- **同步分支**：核对远端任务分支与默认分支的差异，保护未提交和未推送工作。独占未发布分支可 rebase，共用已推送分支默认 merge；共用状态未知时先确认，项目具体规范优先。不直接强推覆盖远端。冲突在任务分支处理，语义不明时先确认；同步后重跑受影响检查并刷新相关评审证据。
- **恢复误提交**：先停止基线提交/推送，将本次修改和提交保留到任务分支并核对完整性；fetch 后确认基线没有其他待保留工作、未被其他 worktree 使用，才恢复为远端状态。不可先重置再找回。任务分支随后同步、验证，再在授权范围内推送/创建 PR。已经推送的远端默认分支通过修复/回退 PR 处理，不强推撤销历史。
- **合入后清理**：核对 PR 已合并和精确 head，验证远端实际删除。需补删时确认 ref 未被复用、没有新增待保留提交且已有清理授权。本地清理前安全切换并同步默认分支，确认没有未提交、未合入或待保留工作，也未被其他 worktree 使用。Squash 后结合 PR 和实际内容核对，不只依赖 Git 合并判断或以安全删除被拒绝为由强删；条件不足保留分支，不批量删除归属不明的历史分支。

## 技术预研 worktree

需要编码验证方案落地时按[阶段 03 预研规则](../../../docs/workflows/03-solution-and-planning.md#编码预研的-worktree-生命周期)使用专用worktree和任务分支，先核对任务归属/其他worktree、remote及固定基线。普通资产维护仍按任务分支执行，不把每次编辑当预研。无Git项目先具备经授权隔离Git载体，不能用普通副本替代。创建/选用路径及分支要可核对，worktree不扩大数据/外部操作权限。

预研结束先将必要可复验代码/配置/数据说明/命令、原始结果/结论保全到工作区外并核对摘要，盘点未提交/未跟踪/忽略材料、其他使用者和仍需工作，再清理准确worktree及无待保留内容的临时分支；支持时优先可恢复归档。成功/失败/无结论均按实际收口；归属不清或保全不足先补并保留，不强删。记录原HEAD/路径/分支、证据位置、实际清理结果；原型不得因清理而自动合入。

## 输出与边界

记录任务分支、实际基线/同步结果、工作归属、操作及检查结果；恢复记录原提交与新位置，清理记录 PR/head、远端删除及本地保留/删除理由。不能验证的条件明确记为未完成。

远端保护/自动删分支设置交给 `github-repository-bootstrap`，PR 评审和合入判断交给 `github-pr-integration` / `merge-readiness`。本技能不合并 PR、不绕过保护，也不把本地同步成功当成远端治理或交付通过。
