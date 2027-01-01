---
template_name: opportunity-requirements-brief
template_version: 1
lifecycle_stages: [1]
traceability_fields:
  - record_id
  - record_type
  - status
  - owner
  - decision_authority
  - risk_level
  - related_records
  - source_version
  - environment_scope
  - evidence
  - created_at
  - updated_at
---

# Opportunity and Requirements Brief

[中文](opportunity-requirements-brief.md)

Use one authoritative record, carried by an existing issue, task or document; a small task may share an existing issue and need no separate research report. The [Phase 01 workflow](../../docs/workflows/01-requirements-and-opportunity.md) (Chinese) is the source for status, six entry conditions and change rules; this template does not define its own status or approval authority. Completion approves solution-design investment only, not development, scheduling or dates; technical feasibility, development and date commitments require an authorized role after Phase 01. Keep every traceability field, write a reason when not applicable, and do not invent data or approvals. The template frontmatter is not the actual record status.

## Traceability

- Record ID:
- Record type: Opportunity and requirements brief
- Record status: To complete | Validating | To decide | Enter solution design | Deferred | Closed
- Owner:
- Decision authority: Actual role/person and source of authority
- Risk level: Low | Medium | High; note the recommendation and actual confirmation separately
- Related records: Upstream source, research, policy, incident and downstream records
- Source/artifact version: Not applicable with reason; otherwise an immutable version, kept separate from the requirement baseline below
- Environment and scope:
- Evidence: Location, time, scope and limits of the source/raw report; sensitive material uses only controlled identifiers
- Created at with timezone:
- Updated at with timezone:

## Raw Signal and Problem

- Original request, requester, sources and time of each:
- Affected users, scenario, current behavior, frequency and scope:
- Actual/expected behavior of the defect and available reproduction conditions (if applicable):
- Current alternatives and known impact:
- User-specified solution/constraints and unverified implementation assumptions (label separately):
- Existing business rules, facts, assumptions, conflicting interpretations and their decision owner:
- Deduplication scope, links to duplicate/similar items and unfinished checks:

## Expected Outcome, Scope and Non-Goals

- Observable improvement and how it is judged (may be qualitative), observation window/guardrails (if applicable):
- Numeric metrics, current baseline/target (if known); otherwise how to obtain them, owner and limits:
- Investment rationale: value/impact, urgency and why solution design is worth funding (qualitative at minimum; state evidence and unknowns separately):
- Complete behavior slice: roles/states, preconditions, inputs, triggers, main flow, scope and non-goals:
- Known time/cost/policy/technical constraints and their sources:

## Behavioral Acceptance and Applicable Non-Functional Requirements

A small task may use items instead of tables; quantification or Given–When–Then is not mandatory. Outcomes must be observable, conditions clear and judgement grounded; cover applicable boundary/failure/permission/cancel/recovery cases and link sources. Do not write only “normal, smooth, friendly” or internal steps.

| Requirement/acceptance ID | Role/condition/trigger and expected outcome | Basis and verification method | Applicable boundary/failure cases | Source problem/constraint and source | Priority |
| --- | --- | --- | --- | --- | --- |

| NFR ID/category | Trigger fact/source or reason not applicable | Agreed threshold or qualitative criterion | Verification method/owner | Key open decision and decision point |
| --- | --- | --- | --- | --- |

No explicit requirement does not mean no requirement; clarify key criteria affecting acceptance in this phase, and do not invent metrics or defer everything. Existing valid standards may be referenced.

## Risk, Controls and Specialist Review

- Affected objects, worst outcome, level trigger and reason, recommendation/actual confirmation, remaining unknowns:
- For high risk, keep every existing trigger (including data migration); do not downgrade because the code change is small or audit/rollback is planned:

| Control/review and applicability reason | Proposed/verified, source and target version | Owner/authorized reviewer | Completion point (before solution design/later) | Actual result/evidence/limits | Stop action when incomplete or failed |
| --- | --- | --- | --- | --- | --- |

Required specialist assessments before solution design must actually be complete; being queued is not a pass. Later verification is carried at its node. Judge risk level and eligibility to enter solution design separately; the Agent does not approve exceptions. Follow the [existing quality gates](../../docs/quality-gates.md).

## Dependencies and Unknowns

| Dependency ID/provider/consumer | Owner, specific content/condition/needed node | Identified/To confirm/Confirmed | Basis/time of actual acceptance | Failure impact/unblock action | Authorized exploration scope/criteria/exit conditions |
| --- | --- | --- | --- | --- | --- |

No reply, contact person or future roadmap does not equal confirmation/current availability. Clarify dependencies that affect scope/acceptance/key risk first; carry the rest under controlled exploration rules without requiring all implementation dependencies to be delivered in advance.

| Unknown ID/question and type | Impact and destination | Owner/decider | Verification goal/criterion or allowed adjustment boundary | Completion/confirmation point, exit and failure action | Current basis and actual conclusion |
| --- | --- | --- | --- | --- | --- |

Types follow the workflow: requirement-decision blocker, technical solution to validate, non-blocking detail, high-risk impact unknown. Keep unclear business rules/acceptance in this phase; do not pre-fill technical exploration as success, and complete specialist assessment first for high-risk unknowns.

## Limited Validation (as needed)

When limited validation is not triggered, state the factual reason and still keep sources and risk judgement. A plan alone is not validation; record “Validating” only after actual work starts with authorization. External research/data access follows actual permissions.

- Assumption and minimal validation method/source:
- Actual owner, approving body/source and timezone-qualified time:
- Confirmed time or cost ceiling, stop/exit criteria:
- Actual execution facts (not started/in progress/finished), results/limits and raw reports:
- Stop and re-decide on reaching the ceiling, no conclusion, new risk or added investment:

## Relative Prioritization (as needed)

- Decision window, value/impact, urgency, evidence/uncertainty:
- Next clarification/validation investment, dependencies/capacity and existing commitments; rough implementation cost is only a constraint:
- Shared prioritization record link, relative order and reason, displaced/waiting items and impact; state facts when nothing is displaced:
- Verification body and constraint for mandatory items (if applicable), new evidence/conditions that can change the order:
- Agent recommendation and items awaiting an authorized owner's confirmation:

## Six Readiness Checks and Actual Decision

Fill evidence/gaps item by item: (1) problem and source evidence; (2) expected outcome, investment rationale and observation method; (3) scope and non-goals; (4) judgeable acceptance and necessary non-functional requirements; (5) risk, dependencies and key unknowns; (6) actual decision to enter solution design. Do not tick only an overall result; an Agent recommendation is not actual approval.

- Agent recommendation, basis and items to confirm:
- Actual confirmation/divergence of involved parties and sources:
- Actual decision, reason, approved scope/limits, decider and source of authority:
- Confirmation time with timezone, corresponding baseline version and decision evidence:
- Unmet items, minimal unblock action, owner and recheck condition:

## Baseline, Status History and Change

- Citable version/revision or file digest, location and upstream source of the requirement baseline:
- Scope/non-goals, behavioral/NFR acceptance, risk/controls, dependencies/unknowns in the baseline and approval location:

Maintain one state per [state, baseline and change rules](../../docs/workflows/01-requirements-and-opportunity.md#状态基线与变更) (Chinese). Distinguish routine confirmation wait from a known key conflict; readiness and closure require an actual authorized decision, and reopening requires re-evaluation.

| Previous status | New status | Reason/basis | Actual actor/source of authority (list recommendation separately) | Time with timezone |
| --- | --- | --- | --- | --- |

| Previous/new baseline and change reason | Affected criteria/risk/dependency/downstream and stale evidence | Return node/confirmer and evidence | Scope that may continue/must wait and reason |
| --- | --- | --- | --- |

Pure wording changes revise the record; business/scope/acceptance changes are re-evaluated in this phase; user/value/priority changes are re-judged; pure technical changes go to Phase 02 (report back to this phase if they affect acceptance, cost constraints or risk). Old approval does not cover new scope and unrelated work does not stop automatically.

- Original record ID/status/source/time, missing history and current re-evidence/re-evaluation result (if applicable):
- Current owner, items to complete/recheck time, or deferral recovery conditions, closure/reopen conditions:

## Phase 02 Handoff and Return

- Actual satisfaction of the six completion criteria; if unmet, do not write approved entry into solution design:
- Current requirement baseline, upstream source, behavioral/NFR acceptance, specified solution constraints/assumption locations:
- Owners, nodes and actual evidence of risks/required controls:
- Dependency/unknown facts and verification/exit conditions, failure actions:
- Scope, reason, actor/authority, time and source of the actual design-investment approval:
- Receiving owner, item-by-item response locations; return to this phase when business meaning is missing, re-judge when value fails:
- Initial documentation impact, ownership and target-project bilingual requirements:
