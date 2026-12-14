# Plan: metadata extension

Kind-specific rules for a plan whose `### Extension Kind` is `Metadata extension` (also meta, OTel, OpenTelemetry); the section contract is in [plan](plan.md). Such an extension implements no datasource: the data is ingested by something outside it (Dynatrace OTel Collector, OTLP ingest endpoint, existing integration) and the extension supplies topology, screens, alerts, dashboards. Everything below replaces the datasource rules in [plan-datasource](plan-datasource.md).

**The extension does not control the data**: it cannot rename a metric, add a dimension, convert a unit or drop a label. The kind is schema-valid: `extension.schema.json` requires only `name`, `version`, `minDynatraceVersion`, `author`; `metrics` and every datasource key are optional.

## Differences from a datasource plan (check all six)

| # | Section | For this kind |
|---|---|---|
| 1 | `### Datasource` | Exactly one line: `None - metadata extension`, pointing to `### Ingest Path`. No receiver, location or ActiveGate prerequisite |
| 2 | `### Ingest Path` | Present |
| 3 | `####` subheadings | Layout groupings only: no ids, no `recommended`, no `default` |
| 4 | Sixth column | `Ingest source` instead of `Source` |
| 5 | `**Metric key match set:**` | Required |
| 6 | Metric keys | Verbatim, byte for byte |

Also: Metric metadata is `(Optional)` in the checklist; no `featureSetsMetadata` anywhere.

## Ingest path: record it, do not choose it

At least three mechanisms carry OTel metrics into Dynatrace (a Dynatrace OTel Collector, the OTLP ingest API, an OTLP endpoint exposed by a OneAgent) and differ in who deploys them and what must exist first. **Ask which one.** Do not infer it from a collector config or exporter block: `otlphttp/dynatrace` names a destination, not an owner.

| Item | Why |
|---|---|
| Mechanism | What actually sends the data, as the user described it |
| Owner | Who deploys and maintains that configuration: extension author, a platform team, or the team that monitors with it |
| Prerequisites | What must exist before any screen renders: collector deployed, pipeline configured, token scoped, receiver enabled |
| Per-metric ingest source | Receiver/pipeline component per metric: the `Ingest source` column |

**Until the user answers, the Mechanism and Owner lines read `unconfirmed`.** A supplied collector config shows how the data is shaped (receiver, processors, exporter), not who runs it, so record it as evidence on a separate line and keep it out of the mechanism:

```markdown
### Ingest Path
- Mechanism: unconfirmed (Open Question 2). Candidates: Dynatrace OTel Collector, OTLP ingest API, OneAgent OTLP endpoint.
- Owner: unconfirmed (Open Question 3).
- Seen in the supplied config: `prometheus` receiver, job `payments-api`, 30s; exporter `otlphttp/dynatrace`.
- Prerequisites: collector deployed and reachable, token with the OTLP metrics scope. Without them the extension installs and shows nothing.
```

The same holds in `### Extension Kind` and `### Technology`: say the data is ingested elsewhere, never name the collector as the mechanism. Once the user answers, replace `unconfirmed` with their words.

State prerequisites plainly: a metadata extension installs cleanly and shows nothing when ingest is missing, which looks like a broken extension.

`Ingest source` fill: ingest config or description naming receivers: the component, named. Payload only: `unknown — ingest config not supplied` plus an Open Question. Neither: same; never invent a receiver.

## Metric keys arrive fixed

Record every key verbatim, dotted (`system.cpu.utilization`) or underscored. The key-design rules of the datasource kind do not apply and must not be applied silently: every screen, alert, tile and topology condition matches the literal key, so tidying `redis_memory_used_bytes` into `redis.memory.used` leaves every chart empty.

**Illegal or reserved ingested keys** (`dt.*`; `:`; `*.hist`/`*.histogram`/`*.summary`/`*.dist`/`*.stat`): the extension cannot alias them. Record verbatim, note the specific conflict, state that the fix is in the ingest configuration (renamed before export) and name the owner. Do not block the plan and do not guess what Dynatrace does on ingest.

**Name and data disagree** (a `_total` that samples as a ratio): the key stays as ingested; the correction goes in `Display name`, `Unit` (the real unit from observed magnitude), and a note that renaming requires an ingest-side change. A reserved suffix does not override an explicit type declaration: `payments.latency.summary` whose OTLP point is a `gauge` is typed `gauge`, with the conflict noted.

## Metric key match set

Topology builds classic source conditions as `condition: $prefix({prefix})` and dashboards derive a metric namespace from it. A datasource extension's keys share a designed prefix; verbatim ingested keys may share one, several or none. State it once as a note beneath the metric tables: the prefix(es) identifying this extension's data, or the explicit key list when there is no usable common prefix.

> **Metric key match set:** prefixes `otel.myapp.` and `otel.myapp.jvm.` — no other ingested metric shares either.

Check both ways: too narrow misses own metrics; too broad captures others'. Keys spanning `otel.redis.*` plus a single `otel.host.cpu.utilization`: list both prefixes or the keys, never bare `otel.`. If undeterminable: `not determinable — {reason}` plus an Open Question.

## Feature sets do not apply

Nothing to opt into, no `featureSetsMetadata`. `####` groupings under `### Metrics by Feature Set` are layout only (screen tabs, dashboard grouping): name them for what they measure (`Throughput`, `Latency`, `Resource usage`). Exact format: `#### {Group name}`, with no id, no em dash and no parenthetical. Never use `####` for commentary.

## Fix it in the ingest, not in the extension

No relabel rule, `droppedDimensions` or `x100` conversion is available. Write each problem as a **prerequisite with a named owner**, not a caveat:

| Problem | Only fix | Consequence if unfixed |
|---|---|---|
| Entity id dimension missing or on only some series | Add in ingest config | Entity fails to resolve for series lacking it |
| Dimension named differently than topology needs | Rename in ingest config | Topology rule matches nothing |
| High-cardinality dimension | Filter/transform in ingest config | Series count and cost grow |
| Ratio arrives where percent wanted | Convert in ingest config | Accept a ratio unit, or tile reads `0.87%` |
| Key illegal or reserved | Rename before export | See above |

## What the extension still owns

`extension.yaml` descriptor (`name`, `version`, `minDynatraceVersion`, `author`, `keywords`, registration blocks for built artifacts; optional `metrics:`; no datasource block); topology keyed on ingested dimensions; screens, alerts, dashboards referencing ingested keys directly; packaging. With no `metrics:` block, **the plan's metric table is the authority** for later consistency checks, which is why verbatim recording matters.

## Test data is authoritative for existence

Inverting the datasource rule: the ingest is authoritative for which metrics exist. A metric named in the report but absent from the ingest cannot be made to appear; planning a chart on it ships an empty tile. Record it as requiring an ingest-side change with an owner, or leave it out. A collector config alone often determines no metric set (a `prometheus` receiver with no allow-list ingests whatever the target exposes): that is a **blocking** open question, not a licence to invent keys; name the capture that settles it (OTLP payload after the pipeline, or a scrape of the target).

## Histograms over OTLP are unconfirmed

The derived names for a `histogram` metric ([plan-metrics](plan-metrics.md)) are documented behavior of the Prometheus datasource. Whether an OTLP histogram or exponential histogram lands under the same names is **not confirmed**. Screens, alerts and dashboards all build queries on those names, so for a histogram-typed row: record the type from observed data; record derived keys as **unverified for OTLP**, saying what they were verified against; confirm actual ingested names on the tenant before building on them. The buckets-vs-aggregate and `droppedDimensions` decisions are unavailable; the only lever is a filter/transform in the ingest config, recorded as a prerequisite with an owner.
