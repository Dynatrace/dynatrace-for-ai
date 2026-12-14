# Plan


Produces exactly one Markdown plan file, `{technology}-extension-plan.md`, the source of truth for every later step. Prerequisite: a research report ([research](research.md)) or a direct technology description, optionally with sample data. Specifics per kind: [plan-datasource](plan-datasource.md), [plan-metadata](plan-metadata.md); sample data: [plan-test-data](plan-test-data.md); entities: [plan-entity-model](plan-entity-model.md). If the caller names an output path, use it.

## Contract (string-matched downstream)

Later steps match these headings literally, including the `###` level and em dashes. Renaming, re-levelling (`##`), paraphrasing or omitting one breaks every consumer. Extra sections are allowed.

| Heading / marker | Datasource kind | Metadata kind | Consumed by |
|---|---|---|---|
| `### Extension Kind` | `Datasource extension` | `Metadata extension` (exactly one of the two strings, then ` — reason`) | scaffold, all builders |
| `### Technology` | name, description, versions or `unspecified` | same | all |
| `### Datasource` | type, LOCAL/REMOTE/BOTH and why, config notes | exactly the one blockquote line shown in the skeleton, nothing else | datasource, scaffold |
| `### Ingest Path` | omit heading entirely | mechanism, owner, prerequisites | otel-config, docs |
| `### Metrics by Feature Set` | `#### {id} — {Display name} (recommended: yes \| no \| n/a)` per set; `default` id literal, `(recommended: n/a)` literal | `####` = layout groupings only, no id, no recommended flag | datasource, screens (tabs), dashboards (grouping), alerts |
| metric table columns | `Metric key \| Display name \| Unit \| Type \| Dimensions \| Source \| Threshold` | sixth column headed `Ingest source` instead of `Source` | all |
| `**Type evidence:**` | one per metric table | one per metric table | datasource, screens, alerts |
| `**Sources:**` | optional, one per metric table: URLs, MIB names or doc sections the table's metrics come from, or `user description` when there is no research | same | docs, review |
| `**Logs:**` | optional, ONE note after the last table: log records and fields the research recommends collecting | not used | datasource |
| `**High-cardinality dimensions:**` | optional, one per metric table: comma-separated dimension keys to drop, or `none` | not used (see [plan-metadata](plan-metadata.md)) | datasource (`droppedDimensions`) |
| `**Metric key match set:**` | not used | ONE note after the last table | topology (`$prefix(...)`), dashboards |
| `### Entity Model` with `**Entities**` and `**Relationships**` tables and `**Notes:**` | required | required | topology (stops if absent), screens |
| `### Deployment Target` | `Classic`, `Platform` or `Both`, one word, then why | same | every builder |
| `### Artifact Checklist` | `- [ ]` lines per matrix | same | informational: `### Deployment Target` decides what is built |
| `### Open Questions` | omit if none | omit if none | all |

Entity table columns: `Entity | Id dimensions | Instance name | Attributes | Identifying metric`. Relationship columns: `From | To | Type`.

`####` under `### Metrics by Feature Set` is reserved: screens turn each into a tab and dashboards group tiles by it, so a `#### Unit notes` ships as a phantom tab. Commentary goes in bold prose: per-grouping notes right below that grouping's Type evidence; whole-plan notes (match set, cross-cutting unit assumptions, excluded metrics) after the final table.

## Step 1: settle the extension kind

| Kind | The extension | Metric data |
|---|---|---|
| Datasource extension | Collects data itself via a datasource type | Extension creates the metrics |
| Metadata extension (also called meta, OTel, OpenTelemetry; write "metadata extension") | Implements no datasource; supplies topology, screens, alerts, dashboards | Already ingested elsewhere (OTel Collector, OTLP endpoint, existing integration) |

Metadata kind when: the metrics already arrive or arrive by a path the extension does not control; there is no endpoint/MBean/OID/query/command to poll; or the request is for screens/topology/alerts/dashboards over existing data. Judge by what the extension would do, not by component names in a config (a `prometheus` receiver means the collector scrapes, not the extension).

**The kind is never assumed.** If the input does not settle it, ask. Then follow [plan-datasource](plan-datasource.md) or [plan-metadata](plan-metadata.md) for every kind-specific rule.

## Step 2: gather the required information

Ask for all six before writing. The fallbacks below apply only when the user cannot answer.

1. Extension kind.
2. Technology: name and version(s).
3. Data path: datasource kind: how data is exposed, mapped to a datasource type, plus collection location. Metadata: what ingests it, who owns that configuration, prerequisites for whoever deploys it.
4. Metrics: datasource: what to collect, grouped into feature sets. Metadata: ingested keys verbatim, grouped only for layout.
5. Entity model ([plan-entity-model](plan-entity-model.md)).
6. Deployment target: Classic, Platform or Both. Often missing from research reports; always confirm. It applies to both kinds (a metadata extension still chooses classic vs OpenPipeline artifacts).

Test data is used when available, not required.

**When an answer cannot be obtained:** ask first; if the user cannot answer or no questions are allowed, never silently pick. Record the question under `### Open Questions`, state the assumption, proceed. Fallbacks:

| Unanswered | Record as |
|---|---|
| Version support | `unspecified` in `### Technology`; never an invented range |
| Test data | a Type evidence note matching actual evidence |
| Metric key match set | `not determinable — {reason}`; never a guessed prefix |
| Deployment target | `Platform` (default for new extensions), flagged as an assumption. Never `Both` (doubles the artifacts), except for an existing classic extension that gains Platform artifacts: `Both`, flagged as an assumption |
| Collection location | `LOCAL` where a OneAgent plausibly runs on the host, else `REMOTE`; flag it: it decides the ActiveGate prerequisite and whether a `RUNS_ON` edge to `HOST` is buildable |
| Technology name | Most specific name the input supports, labelled as derived and from what (a `service.name`, an exporter name) |

## Step 3: assemble

1. Settle kind; read the kind file.
2. Parse input; extract technology and versions (ask if no input states them).
3. Establish the data path per the kind file.
4. Test data: identify format and extract observed metric names, samples, label keys ([plan-test-data](plan-test-data.md)). If none supplied, ask once; if still none, mark every naming-derived type as an assumption. A partial sample is the common case: verified for what it covers, assumed for the rest.
5. Assemble metrics per the kind file; derive the entity model.
6. If a `histogram` metric will have percentiles queried, state that DQL `timeseries percentile` needs DPS with the Metrics powered by Grail rate card.
7. Apply the artifact matrix; write the file.

## Plan skeleton

````markdown
# {Technology} Extension Plan

### Extension Kind
{Datasource extension | Metadata extension} — {one-line reason}

### Technology
{Name, description, version support or `unspecified`}

### Datasource
{Datasource kind: type, LOCAL/REMOTE/BOTH and WHY, endpoint or query details, config notes; REMOTE: ActiveGate module requirement.}
{Metadata kind, this line only:}
> **None - metadata extension.** See `### Ingest Path`.

### Ingest Path
{Metadata kind ONLY; omit for datasource. Mechanism, owner, prerequisites. Mechanism and owner read `unconfirmed` until the user answers; a supplied config goes on a `Seen in the supplied config` line ([plan-metadata](plan-metadata.md)).}

### Metrics by Feature Set

#### default — Core metrics (recommended: n/a)   <- datasource kind only; a metadata plan deletes this heading
| Metric key | Display name | Unit | Type | Dimensions | Source | Threshold |
|---|---|---|---|---|---|---|
| | | | | | | |

**Type evidence:** {see below}

**Sources:** {optional: where this table's metrics come from}

**High-cardinality dimensions:** {datasource kind, optional: keys from this table's Dimensions column, or omit the line}

#### {id} — {Display name} (recommended: yes | no)
{One-line description.} {Table as above.}

**Metric key match set:** {metadata kind only, once, after the last table}

**Logs:** {datasource kind, optional, once after the last table: log records and fields to collect}

### Entity Model

**Entities**

| Entity | Id dimensions | Instance name | Attributes | Identifying metric |
|---|---|---|---|---|

**Relationships**

| From | To | Type |
|---|---|---|

**Notes:** {what the columns cannot express}

### Deployment Target
{Classic | Platform | Both} — {why}

### Artifact Checklist
- [ ] extension.yaml (data collection config)          <- datasource kind
- [ ] extension.yaml (descriptor only — no datasource) <- metadata kind
- [ ] Metric metadata                                  <- "(Optional)" for metadata kind
- [ ] Dashboards — classic            <- Classic or Both
- [ ] Dashboards — platform           <- Platform or Both
- [ ] Entity screens — classic        <- Classic or Both
- [ ] Entity screens — platform       <- Platform or Both
- [ ] Topology rules — classic        <- Classic or Both
- [ ] Topology rules — platform       <- Platform or Both
- [ ] Alerts — classic                <- Classic or Both
- [ ] Alerts — platform               <- Platform or Both

### Open Questions
{Each unanswered question with the assumption used. Omit the heading if none.}
````

The `<-` annotations are guidance; emit only the lines that apply. The `default` heading keeps the same shape as other sets (id `default`, `(recommended: n/a)` literal, display name free) and omits only the description line. A metadata plan has no `default`, no `recommended`.

**No metric keys derivable** (e.g. a collector config with no allow-list): do not invent plausible keys. Leave `### Metrics by Feature Set` as one line saying the set is not yet determinable, name the capture needed (an OTLP payload or a scrape), and record a **blocking** open question. Downstream artifacts match literal keys; invented keys ship tiles, conditions and alerts that match nothing.

## Column reference

| Column | Meaning |
|---|---|
| Metric key | Datasource: the key you design ([plan-datasource](plan-datasource.md)). Metadata: the ingested key verbatim ([plan-metadata](plan-metadata.md)) |
| Display name | Human label; where a corrected understanding of a misleadingly named metric lands. The research Description column has no plan column: the datasource step writes each metric's one-line `description:` from Display name, Unit and Source, adding no new claims |
| Unit | Closed enum, see [plan-metrics](plan-metrics.md). 0/1 status or `up`: `State` if it enumerates a status, else `Unspecified`. Dimensionless OTLP `unit: "1"`: `Unspecified`, or `Ratio` if genuinely a proportion. Values outside the enum fail schema validation |
| Type | `gauge`, `count`, `histogram` (`gauge_statcounter` also valid for JMX and PMI). Never `counter` (Prometheus term). Drives alert `aggregationType` and `sum()` vs `avg()` in charts. A `histogram` row records the base key only, never a derived one: see [plan-metrics](plan-metrics.md) for the derived-key contract |
| Dimensions | Observed label/tag/column keys verbatim, including casing and dots. Keys only: no research markers such as `(!) high cardinality`; a dimension to drop goes on the table's `**High-cardinality dimensions:**` line and stays in this column |
| Source | Datasource: collection expression in the technology's vocabulary. Metadata: header is `Ingest source`: the receiver/pipeline component; `unknown — ingest config not supplied` if only a payload was given; never invented |
| Threshold | Static threshold: direction, number in the metric's own Unit, aggregation (`AVG`, `MIN`, `MAX`, `SUM`, `COUNT` or `MEDIAN`): `> 90 (AVG)`, `< 1 (MIN)`. Platform alerts need an integer, so prefer a unit where the value is integral. `—` = auto-adaptive detection (seasonal only if stated in Notes); `none` or empty = no alert; `unknown` = warranted but no justifiable value (add to Open Questions). Fill only metrics worth alerting on. From a research report: `above 80` becomes `> 80 (AGG)` (`AGG` as the report states, else `AVG` for a gauge and `SUM` for a count); the report's `—` means no actionable alert, so it becomes `none`, never the plan's `—` |

**Type evidence** (one note under every metric table; wording must match the actual evidence, and overstating it is worse than omitting it):

| Evidence | Note |
|---|---|
| Observed data declaring types (`# TYPE`, SNMP syntax, OTLP data-point kinds) | `**Type evidence:** derived from {source}. No evidence for {metric} — assumed gauge.` |
| Types stated by user or ingest config, no captured sample | `**Type evidence:** declared in {source}, not observed — no payload captured.` |
| Names only | `**Type evidence:** none — all types inferred from naming convention.` |
| No keys established | `**Type evidence:** n/a — no metric set established; see ### Open Questions.` |

Mixed evidence is normal; say so. Where observed data contradicts what you know about the technology (a label the stock exporter does not emit), the observed data wins: record it verbatim and note the conflict.

## Artifact matrix

Every cell marked yes is a required artifact. Both = classic and platform variants of dashboards, screens, topology and alerts. The checklist repeats these rows as a summary; it is not a build input.

| Artifact | Classic | Platform | Both |
|---|---|---|---|
| `extension.yaml` (descriptor, plus collection config for datasource kind) | yes | yes | yes |
| Metric metadata (optional for metadata kind; build only if the ingested metrics have no existing metadata, confirm before omitting) | yes | yes | yes |
| Dashboards: classic (`extension/dashboards/*.json`) | yes | no | yes |
| Dashboards: platform (`extension/documents/*.dashboard.json`) | no | yes | yes |
| Entity screens: classic (`screens:` in `extension.yaml`) | yes | no | yes |
| Entity screens: platform (`extension/screens/*.screen.json`) | no | yes | yes |
| Topology: classic (`topology:` in `extension.yaml`) | yes | no | yes |
| Topology: platform (`extension/openpipeline/`) | no | yes | yes |
| Alerts: classic (JSON files in `extension/alerts/`, legacy metric-event input format, registered via `alerts:`) | yes | no | yes |
| Alerts: platform (inline `alertTemplates:` in `extension.yaml`: analyzer plus DQL `timeseries` query plus `eventTemplate`) | no | yes | yes |

## Rules

- Never assume kind or deployment target; fallbacks are recorded assumptions, not silent picks.
- Every metric table has a Type evidence note; a metadata plan has a Metric key match set.
- No datasource type, location, ActiveGate prerequisite, `default` set or `recommended` flag in a metadata plan.
- Version range, deployment target or ingest mechanism absent from the input must appear in Open Questions.
- An ingest mechanism or owner the user has not stated is written `unconfirmed`, never inferred from an exporter or receiver name.
- All plan sections at `###`.
