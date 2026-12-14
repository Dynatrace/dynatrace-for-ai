---
name: dt-extension-plan
description: 'Use to research a technology and write the plan for a Dynatrace Extensions 2.0 extension: metrics, entities, ingest path, deployment target and artifact checklist. Triggers include "new extension", "research a technology", "extension plan" and "where was I".'
license: Apache-2.0
---

# Dynatrace Extension Plan

**Recommended model:** Opus-class or equivalent. The plan is the source of truth for every later phase, and the research behind it is open-ended.

Phases 1-2 of building an Extensions 2.0 extension: research a technology, then write the plan. The plan file `{technology}-extension-plan.md` is the single source of truth for every later phase, which `dt-extension-development` carries out. Read only the reference the current phase needs.

## Inputs

| Given | Start at |
|---|---|
| A technology to monitor, optionally with sample data | Phase 1 |
| An existing research report | Phase 2 |
| An existing plan file | Done: hand off to `dt-extension-development` |
| An existing extension directory | Plan from its descriptor; see Resume detection below |

If none is clear, ask. Ask for everything a phase needs before starting it, then run the phase without interruption. Confirm only between phases.

## Phases

| # | Phase | Read | Done when | Skip when |
|---|---|---|---|---|
| 1 | Research | [research](references/research.md) | `*-research*.md` exists | Report already exists, or the technology is described directly |
| 2 | Plan | [plan](references/plan.md) | `*-extension-plan.md` exists | Plan already exists |

[plan](references/plan.md) points to the datasource, metadata, metrics, entity-model and test-data references it needs.

## Resume detection

Search the working directory and the extension directory. First match from the top is the last completed phase.

| Signal | Completed | Next |
|---|---|---|
| `*-extension-plan.md` | 2 | Hand off to `dt-extension-development`, phase 3 |
| `*-research*.md` | 1 | 2 |
| none | 0 | 1 |

Confirm with the user. An extension directory with `extension.yaml` but no plan is not a resume case: write the plan from the existing descriptor, dashboards and alerts, then hand off. Ask whether to keep the shipped metric model or redesign it: [plan-datasource](references/plan-datasource.md#planning-from-an-existing-extension).

## Hand-off

- Tell the user the plan path and that `dt-extension-development` builds from it.
- The plan's headings are string-matched by that skill ([plan](references/plan.md), Contract). Never rename, re-level or omit one.
- Say which questions the plan left open; the development skill does not re-ask what the plan states.
- The plan lives outside `extension/` (the build packages that folder); the extension repository root is fine.

## Rules

- Do not invent metrics, thresholds, entity types or dimensions. Everything in the plan comes from a source named in the research or from the user.
- Metric key, unit and histogram rules belong to `dt-extension-development` (its `metrics` reference); the plan carries the table columns and the unit names only.
- Ask the user; do not assume the deployment target or the extension kind. If the user cannot answer, record the assumption per the fallbacks in [plan](references/plan.md) and proceed.
- Between phases (research to plan, plan to hand-off), summarise what was produced and confirm before the next. When nobody can answer (a subagent, a scripted run, no reply), proceed on the fallbacks and list each assumption in the summary.
- Do not report a phase as complete while the plan still has an unstated source: a metric row whose origin is neither a source named in the research nor something the user said. A direct description from the user is a source; name it `user description` on the table's `**Sources:**` line.

