---
name: dt-extension-development
description: 'Use when building, extending or resuming a Dynatrace Extensions 2.0 extension from a plan: scaffold, datasource (SQL, SNMP, JMX, Prometheus, WMI, PMI, Python), topology, screens, dashboards, alerts and OpenTelemetry collector configuration, an upgrade to the latest Dynatrace, or building, signing and uploading to a development tenant to verify it. Also converts classic screens to platform screens and fixes or reviews existing screen and dashboard files. Triggers include "extension.yaml", "add a dashboard", "add an alert", "add topology", "convert classic screens", "build the extension" and "where was I".'
license: Apache-2.0
---

# Dynatrace Extension Development

**Recommended model:** Sonnet-class or equivalent.

Phases 3-9 of building an Extensions 2.0 extension, from the plan to alerts, collector config, and a signed build verified on a development tenant. Phases 1-2 (research, plan) belong to `dt-extension-plan`, which writes the plan file this skill reads. Each phase has one reference; read only the ones the current phase needs. The plan is the single source of truth for every phase.

## Inputs

| Given | Start at |
|---|---|
| A plan `*-extension-plan.md` | Phase 3 |
| A plan and an existing extension directory | Resume detection below |
| An existing classic extension to upgrade to the latest Dynatrace | [Upgrading an existing extension to the latest Dynatrace](#upgrading-an-existing-extension-to-the-latest-dynatrace) |
| A technology or a research report, but no plan | Use `dt-extension-plan` first |

With no plan, do not invent one: hand over to `dt-extension-plan`, then return here. If none of the inputs is clear, ask. Ask for everything a phase needs before starting it, then run the phase without interruption; confirm only between phases (see Rules).

## Tools

Check the tools for the phases the user will run before starting, and say what is missing. Install only with the user's agreement. Install and usage detail for phases 8 and 9: [tooling](references/build/tooling.md).

| Tool | Needed by | Required |
|---|---|---|
| `uv` (or Python 3 with `pyyaml jsonschema referencing`) | Every phase that runs a script in `scripts/` | Strongly encouraged; see Schemas, Running scripts |
| `dt-sdk` >= 1.11.1 (`pip install "dt-extensions-sdk[cli]>=1.11.1"`; `dt-sdk upload --help` must list `--active`) | Phase 8 build and sign; phase 9 validate and upload | Yes for those phases |
| A signing key and certificate (`developer.pem`) | Phase 8 | Yes for phase 8; see [certificates](references/build/certificates.md) |
| A development tenant URL and token in `DT_API_URL` and `DT_PLATFORM_TOKEN` or `DT_API_TOKEN` | Phase 9 | Yes for phase 9; without them phase 9 is reported as not run |
| `dtctl` with a context for the tenant | Phase 9 confirmation; DQL checks in phase 6 | Optional; the checks it covers are reported as not run without it |
| `dynatrace-otel-collector` | Phase 7 validation | Only when the extension has a collector config |
| Dynatrace MCP server | DQL checks for screens and dashboards in phase 6 | Optional; those steps are left to the user without it |

## Phases

| # | Phase | Read | Done when | Skip when |
|---|---|---|---|---|
| 1-2 | Research, plan | `dt-extension-plan` | `*-extension-plan.md` exists | Plan already exists |
| 3 | Scaffold | [scaffold](references/scaffold.md) | `extension.yaml` exists with project tree | Project already populated |
| 4 | Datasource and metrics | [datasource](references/datasource.md) and the type's file linked there, [metrics](references/metrics.md) | `metrics:` and datasource blocks in `extension.yaml` | Metadata extension: skipped when the user confirms the metric metadata already exists in Dynatrace; otherwise only the `metrics:` block is written, never a datasource block |
| 5 | Topology | [topology-classic](references/topology-classic.md) / [topology-platform](references/topology-platform.md) | `topology:` block or `openpipeline/*.pipeline.json` | Never |
| 6 | Screens, dashboards, alerts | [screens-classic](references/screens-classic.md) / [screens-platform](references/screens-platform.md), [dashboards-classic](references/dashboards-classic.md) / [dashboards-platform](references/dashboards-platform.md), [alerts-classic](references/alerts-classic.md) / [alerts-platform](references/alerts-platform.md) | See below | Never |
| 7 | Collector config | [otel](references/otel.md) | `otel/{technology}-collector.yaml` exists and `dynatrace-otel-collector validate` passed | Extension needs no collector |
| 8 | Build | [build](references/build.md) | A signed `custom:` bundle and `dist/build-report.json` exist and `scripts/bundle.py check` passes | The user declines; re-run after any change |
| 9 | Verify | [verify](references/verify.md) | The bundle validated, uploaded and listed on a development tenant | No tenant variables set, or the user declines |

Phase 6 items run in this order, because classic screens own the `func:` calculated metrics that classic dashboards and alerts read:

1. Screens first when the deployment target includes Classic. Then dashboards and alerts in parallel.
2. On a Platform-only target no `func:` entries exist, so all three may run in parallel.
3. Inside a subagent (the upgrade path below) the items run one after another in the order above.

Subagents start without context and cannot ask questions. Resolve every question before launching them. Each brief contains:

- the extension directory, the plan path and the deployment target;
- the `minDynatraceVersion` (the subagent fetches the schema bundle itself, see Schemas);
- the one reference per target to read (the Phase 6 table);
- what it may edit, and nothing else. Screens: `screens:`, `screens/*.screen.json` and the `func:` entries in `metrics:`. Dashboards: `dashboards:`, `documents.dashboards:` and their JSON files. Alerts: `alerts:`, `alertTemplates:` and `alerts/*.json`. All three edit the shared `extension.yaml` only with targeted edits after re-reading it, never a whole-file rewrite;
- the rule below.

**Default and report.** A subagent never waits for an answer. If the plan and the reference do not settle a question, it applies the reference's stated default, or the narrower choice when none is stated, and lists the choice under "Assumptions" in its result. The main agent merges those lists into the phase summary.

Dashboards copy smartscape `nodeType` / `nodeIdFieldName` from the phase 5 pipeline JSON, so subagents must read the files, not a summary.

Phase 6 is done per item when its files are present for every variant the deployment target requires (see Resume detection):

| Item | Present |
|---|---|
| screens | `screens:` block, or `screens/*.screen.json` |
| dashboards | `dashboards/*.json`, or `documents/*.dashboard.json` |
| alerts | `alerts/*.json`, or `alertTemplates:` block |

## Existing screens and dashboards

Phase 6 builds artifacts from a plan. When the extension already has platform screens or dashboards and the task is to change them, read the one reference for the task:

| Task | Reference |
|---|---|
| Convert classic `screens:` cards to platform screens, or add the tab a card is missing | [screens-platform/convert-classic](references/screens-platform/convert-classic.md) |
| Fix a broken or empty query in a screen (`classicEntitySelector`, `toSmartscapeId()` quoting, `dt.entity.*`, duplicate aliases, raw entity ids) | [screens-platform/fix-queries](references/screens-platform/fix-queries.md) |
| Add a recurring visualization: parent link in Properties, state column, series colors, sparkline | [screens-platform/patterns](references/screens-platform/patterns.md); screen content best practice: [screens-platform/design](references/screens-platform/design.md); status colors, palettes, chart choice: [visual-design](references/visual-design.md) |
| Review existing screens against a layout standard, or apply a documented update, inventing no content | [screens-platform/review-existing](references/screens-platform/review-existing.md) |
| Entity links, count tiles and metric tables in a dashboard document, or an audit for `dt.entity.*` | [dashboards-platform/entity-links](references/dashboards-platform/entity-links.md) |

Run every changed query on a tenant ([fix-queries](references/screens-platform/fix-queries.md#verifying-a-query)). Anything these references say about schema shape yields to [screens-platform](references/screens-platform.md) and [dashboards-platform](references/dashboards-platform.md).

## Deployment target

The plan's `### Deployment Target` (Classic, Platform, Both) selects the variant file for phases 5-6. `Both` builds both. Only the plan decides this, never the cluster version. A metadata extension (no datasource) never gets a datasource block. Ask once, before phase 4, whether its metric metadata already exists in Dynatrace: if it does, phase 4 is skipped; if not, or the user cannot answer, phase 4 writes the `metrics:` block alone ([datasource](references/datasource.md)). It still needs topology, screens, dashboards and alerts.

## Plan pre-flight

Before phase 4 (scaffold may still run), read the plan's `### Open Questions`. Stop and report, rather than assume, when any of these holds:

- an Open Question is marked **blocking**;
- `### Metrics by Feature Set` is the one-line "not yet determinable" form or has no metric table;
- on a metadata extension, `**Metric key match set:**` reads `not determinable`: topology needs it.

An assumed key set builds tiles, conditions and alerts that match nothing. Name what the plan needs (for example an OTLP payload or a scrape), and resume once the plan is updated.

## Resume detection

Paths are relative to the directory holding `extension.yaml`. The checks presuppose a plan: its `### Extension Kind` and `### Deployment Target` say which artifacts are expected. Check each phase in order; resume at the first phase whose check fails, and list only the missing items (for `Both`, the missing variant). Confirm with the user.

| Phase | Done when |
|---|---|
| no plan | Not resumable here: use `dt-extension-plan`, then return |
| 2 | `*-extension-plan.md` exists |
| 3 | `extension.yaml` exists with the project tree |
| 4 | Metadata extension: `metrics:` present, or the user confirmed the metadata already exists. Declarative: the datasource block and `metrics:`. Python: `python:` with `featureSets`, `metrics:` and `{module}/__main__.py` (the scaffold already writes `python:`, without `featureSets`) |
| 5 | Classic: `topology:`. Platform: `openpipeline:` registered in `extension.yaml` and every listed file exists. Both: both |
| 6 | Each item in the table above is present for each required variant: Classic needs the classic variant, Platform the platform variant, Both needs both. Alerts are also done when the plan's Threshold column is `none`, empty or `unknown` on every row: no alert is planned. A `—` (auto-adaptive) row still needs an alert |
| 7 | `otel/*-collector*.yaml` exists, or the plan needs no collector |
| 8 | `dist/build-report.json` exists and `scripts/bundle.py check .` prints `ok` (offline; a changed project file means build again) |
| 9 | No file check: run it after every build and when the user asks, if the tenant variables are set |


## Upgrading an existing extension to the latest Dynatrace

For an extension that already ships (classic dashboards, alerts) where the job is to add the Platform artifacts. Same phases, with these changes:

1. **Start at phase 2, through `dt-extension-plan`.** There is no research report and usually no ticket. The existing `extension.yaml`, dashboards, alerts, metric metadata and README are the technology description it plans from; phases 3-7 then run here.
2. **Ask once, before starting:** the deployment target (default `Both`: keep every classic artifact, add the Platform ones), whether the metric metadata already exists in Dynatrace (phase 4 skip), and how far the run goes.
3. **Phase 3 is not a scaffold.** Do not run `scaffold.py` over the existing project. The upgrade sets the `minDynatraceVersion` floor per [scaffold](references/scaffold.md#mindynatraceversion-for-an-upgrade).
4. **Pass the plan path explicitly**, outside `extension/` (the build packages that folder); the repository root is fine.
5. **Branch and commits.** Work on a branch (`feature/upgrade`): the layout commit first if the repository needs one, then one commit per phase. Release notes go in `CHANGELOG.md`; leave `changelog.txt` alone.
6. **The PR description is the review document.** State: what was added per artifact type; what stayed classic; the `minDynatraceVersion` change and how it was chosen; any ingest or routing prerequisite ([topology-platform](references/topology-platform.md#when-the-source-file-applies)); every name or dimension assumed rather than seen in Grail data; what could not be validated. Never describe an unvalidated query as verified.
7. **Several extensions at once:** one agent per extension, each in its own clone and its own subfolder of the shared scratch space. An agent cannot launch subagents, so inside it the phase 6 items run one after another.

## Schemas

Phases 3-6 validate against the extension schema bundle. The version is `minDynatraceVersion` in `extension.yaml`; pass `--version` to both calls:

```bash
uv run <skill-dir>/scripts/schema.py --check --version $VERSION   # offline; prints the schema dir, or "cannot be found" with the reason
uv run <skill-dir>/scripts/schema.py --version $VERSION           # downloads on a miss, nothing if the bundle is complete; silent on success
```

- **Running scripts.** `uv` is strongly encouraged but not required. With `uv`, every script in `scripts/` runs as `uv run <skill-dir>/scripts/<script>` (`<skill-dir>` is the absolute path of this skill's directory), and `uv` supplies the dependencies. `schema.py` and `scaffold.py` use only the standard library; `check.py` needs PyYAML; `validate.py` also needs `jsonschema` and `referencing`. Do not use `python3`, `ruby` or `grep` in checks: they are missing or differ on Windows.
  - If `uv` is not on `PATH` (`uv --version`), offer to install it first. Install it only if the user agrees.
  - If the user declines or cannot install it, use plain Python. Every `uv run <skill-dir>/scripts/<script> ARGS` in this skill and its references becomes `python <skill-dir>/scripts/<script> ARGS`. Once per environment, and only before the first `check.py` or `validate.py` call, run `python -m pip install pyyaml jsonschema referencing` (a virtual environment is fine). `schema.py` and `scaffold.py` need no install.
  - Plain Python gives the same results; only the dependency handling differs. State in the final report that `uv` was not used.
- Offline consistency checks are in `scripts/check.py` (`parse`, `root-keys`, `units`, `feature-sets`, `scope`, `tokens`, `python-block`, `python-module`, `dashboard-nodes`); the references name the one each step needs.
- **Where to run.** Call each script by its absolute path and stay in the project root (the directory that holds `extension/`); never change into the skill directory, or relative arguments resolve inside the skill. Relative paths in commands (`extension/extension.yaml`) are relative to the project root.
- The schema bundle is flat (no `screens/` subdirectory) and lives in a temp directory, never in the project. Do not copy it in.
- Both calls reach GitHub. On a traceback or `HTTPError`, retry once. If it still fails, continue from the references and state in the final report which checks did not run. A version error means `minDynatraceVersion` is wrong; fix it in scaffold.
- Validate a file against a schema with `scripts/validate.py <schema-dir> <schema-file> <file> [--path <top-level-key>]` (PEP 723 script: `uv run` pulls `jsonschema`, `referencing` and `pyyaml` itself; with plain `python` install them first, see Running scripts). `<schema-file>` is `extension.schema.json` for the descriptor, `alert.templates.schema.json --path alertTemplates` for one block, `invExDefinition` / `entityDetailsDefinition` for screens, `openpipeline.pipeline.schema.json` / `openpipeline.source.schema.json` for OpenPipeline. It exits 1 on any error. It skips schema patterns Python's `re` cannot compile and prints a count: a pass is then not a full validation, so say so. A legacy descriptor's `<%=...%>` tokens fail the `name` and `version` patterns: render them first. Expected non-defects: the `strategy` key topology requires inside `fieldsToExtract`, and the `source.json` divergences listed in [topology-platform](references/topology-platform.md).
- Do not report a phase as verified when schema validation never ran.

## Rules

- Do not invent metrics, thresholds, entity types or dimensions. Everything referenced must exist in the plan (and in `extension.yaml` `metrics:` for non-metadata extensions).
- Metric, unit and histogram rules are in [metrics](references/metrics.md) and apply to every phase.
- Validate each phase's output before moving on: files parse (`check.py parse`), schema check, and the cross-reference checks in the phase's reference.
- Questions are asked once, before a phase starts, and include every value and rule violation the phase will need. None are asked inside a phase. After each sequential phase, summarise what was produced and confirm before the next.
- When nobody can answer (a subagent, a scripted run, no reply), record the assumption per the fallbacks in the references, proceed, and list it under "Assumptions" in the phase summary.
- For DQL syntax defer to `dt-dql-essentials`.

