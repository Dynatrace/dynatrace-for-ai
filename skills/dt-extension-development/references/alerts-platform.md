# Alerts: platform


Builds the inline `alertTemplates:` block in `extension.yaml` (Davis analyzers with DQL queries). Prerequisites and shared rules (critical conditions only, never invent metrics or thresholds, histogram keys, deployment target) are in [alerts-classic.md](alerts-classic.md); topology must already define the entity/node types referenced here. Platform alerts need no files. Validate the block against `alert.templates.schema.json` from the schema bundle (see SKILL.md, Schemas).

## Template structure

Example for deployment target `Both` (classic entity key and smartscape key):

```yaml
alertTemplates:
  - title: "SQL Server is unreachable"
    description: "SQL Server is unreachable"
    analyzer:
      name: dt.statistics.ui.anomaly_detection.StaticThresholdAnomalyDetectionAnalyzer
      input:
        query: "timeseries avg(`sql-server.uptime`), by:{`dt.entity.sql:sql_server_instance`, `dt.smartscape.db_instance_mssql`}, interval:1m"
        violatingSamples: 5
        slidingWindow: 5
        dealertingSamples: 5
        threshold: 0
        alertCondition: BELOW
        alertOnMissingData: true
    eventTemplate:
      event.name: "SQL Server is unreachable"
      event.description: "The {metricname} value of {severity} was {alert_condition} threshold of {threshold}."
      event.type: AVAILABILITY_EVENT
      dt.source_entity: "{`dt.entity.sql:sql_server_instance`}"
      dt.smartscape_source.id: "{`dt.smartscape.db_instance_mssql`}"
```

`title`, `description` (may be blank), `analyzer`, `eventTemplate` are required. `executionSettings: {}` is permitted.

## Analyzers

| `analyzer.name` | Model | `alertCondition` | Extra input field |
|---|---|---|---|
| `dt.statistics.ui.anomaly_detection.StaticThresholdAnomalyDetectionAnalyzer` | Fixed threshold; value does not change | `ABOVE`, `BELOW` | `threshold` |
| `dt.statistics.ui.anomaly_detection.AutoAdaptiveAnomalyDetectionAnalyzer` | Learned baseline; non-patterned change | `ABOVE`, `BELOW`, `OUTSIDE` | `numberOfSignalFluctuations` |
| `dt.statistics.ui.anomaly_detection.SeasonalBaselineAnomalyDetectionAnalyzer` | Time-patterned (daily/weekly) behaviour | `ABOVE`, `BELOW`, `OUTSIDE` | `tolerance` |

`RecordAnomalyDetectionAnalyzer` is schema-valid but not a metric analyzer; do not use it. A `—` plan row asks for a baseline analyzer; build no baseline analyzer otherwise.

Common `input` fields, all required: `query`, `slidingWindow`, `violatingSamples` (must be <= `slidingWindow`), `dealertingSamples`, `alertCondition`, `alertOnMissingData`.

- `threshold` is in the base unit of the metric (bytes, milliseconds) and must be an integer. The plan's `N` is in the metric's declared unit, so it is usable as is when integral. A fractional `N` (for example `> 0.9` on a `Ratio`) cannot be used: scale the query so the threshold is integral (`avg(...) * 100`, threshold `90`) and say so in the report.
- `numberOfSignalFluctuations`: 0-10 (default 1), **integer** here. Classic allows a float; a fractional value copied from a classic file fails validation.
- `tolerance`: float 0.1-10 (default 4); higher means a broader band.
- Platform has no `samples`, `alertingOnMissingData`, `severity` or `metricId` (those are classic).

## Query rules

**Metric key spelling.** Platform queries use the key spelling the topology pipeline matches. Grail drops the classic `.count` suffix, so platform queries use the bare key ([topology-platform](topology-platform.md#metric-key-spelling-in-grail)); verify it on a tenant that holds the data and flag an unverified spelling in the report.

- DQL `timeseries` with `by:{...}` and an explicit `interval:1m`. No `from:` or `to:`: the analyzer supplies the timeframe and rejects them. See the dt-dql-essentials skill for DQL syntax.
- `by:{...}` must include every dimension used in placeholders and the identifier keys below; each must be a dimension the metric carries.
  - **`Platform`:** the smartscape key `dt.smartscape.x` and no `dt.entity.*` key. A Platform-only topology creates smartscape nodes only, and `dt.entity.*` is the classic identifier. Take the key from the phase 5 pipeline JSON as [dashboards-platform](dashboards-platform.md) does: the matching processor's `nodeIdFieldName` verbatim when it is already a `dt.smartscape.*` value, otherwise the node type lowercased with underscores kept. Do not spell it from the plan's entity name.
  - **`Both`:** the classic entity key `dt.entity.x` (`x` an entity type from the plan's `### Entity Model`, verbatim) and the smartscape key.
  - A series the pipeline does not route carries no smartscape field, so the event cannot bind to a node: see the routing prerequisite in [topology-platform](topology-platform.md#when-the-source-file-applies).
  - Platform-only identifiers are not yet verified on a tenant; say so in the report.
- Backtick-quote keys containing special characters, colons or dots where needed.
- Derived histogram keys keep `.count`, are backtick-quoted and aggregate with `sum()`; average observed value can be computed inline (aggregate both sides before dividing; see [metrics](metrics.md)):

```dql
timeseries { total=sum(`my.ext.http.response.time_sum.count`),
             obs=sum(`my.ext.http.response.time_count`) }, by:{`dt.smartscape.my_instance`, instance_id}, interval:1m
| fieldsAdd avg_observed = total[] / obs[]
| fieldsRemove total, obs
```

`threshold` for these is in the derived series' unit: a count for `_count`, the base metric unit for `_sum.count` and the average.

## eventTemplate

| Field | Req | Notes |
|---|---|---|
| `event.name` | yes | Short name |
| `event.description` | yes | Supports placeholders |
| `event.type` | yes | `AVAILABILITY_EVENT`, `CUSTOM_ALERT`, `CUSTOM_ANNOTATION`, `CUSTOM_CONFIGURATION`, `CUSTOM_DEPLOYMENT`, `CUSTOM_INFO`, `ERROR_EVENT`, `MARKED_FOR_TERMINATION`, `PERFORMANCE_EVENT`, `RESOURCE_CONTENTION_EVENT` |
| `dt.source_entity` | `Both` only | ``"{`dt.entity.x`}"``, `x` an entity type from the plan's `### Entity Model`, verbatim. Omit on `Platform` |
| `dt.smartscape_source.id` | yes | ``"{`dt.smartscape.x`}"``, the same field as in `by:{...}` |

### Placeholders

`event.description` (optionally `event.name`): `{alert_condition}`, `{baseline}`, `{entityname}`, `{metricname}`, `{missing_data_samples}`, `{severity}` (the metric value that fired), `{threshold}`, `{dims:key}`.

- `{dims:key}` takes the bare dimension name as in the metric data (`{dims:host.name}`), while the query's `by:{...}` also uses the bare name. A bare `{key}` does not resolve. A colon or `dt.entity.` prefix inside `{dims:...}` is always wrong.
- `{severity}`, `{threshold}`, `{baseline}` are not usable with `alertCondition: OUTSIDE`.
- The baseline example below adds `| fieldsAdd metricname="<key>"` to the query and references it as `{dims:metricname}`.

## Baseline example

```yaml
- title: "F5 LTM - Virtual Server High CPU"
  description: ""
  executionSettings: {}
  analyzer:
    name: "dt.statistics.ui.anomaly_detection.AutoAdaptiveAnomalyDetectionAnalyzer"
    input:
      query: |-
        timeseries avg(com.dynatrace.extension.f5.bigip.virtualserver.stat.vs.usage.ratio1m), by:{`dt.smartscape.f5_ltm_virtual_server`, instance.name, virtualserver.name, `dt.entity.f5:virtualserver`}, interval:1m
        | fieldsAdd metricname="com.dynatrace.extension.f5.bigip.virtualserver.stat.vs.usage.ratio1m"
      alertOnMissingData: false
      violatingSamples: 3
      slidingWindow: 5
      dealertingSamples: 5
      alertCondition: ABOVE
      numberOfSignalFluctuations: 1
  eventTemplate:
    event.name: "F5 LTM - Virtual Server High CPU"
    event.description: "Virtual Server {dims:virtualserver.name} on {dims:instance.name} registered high CPU. The {dims:metricname} value of {severity} was {alert_condition} {threshold}."
    event.type: RESOURCE_CONTENTION_EVENT
    dt.source_entity: "{`dt.entity.f5:virtualserver`}"
    dt.smartscape_source.id: '{`dt.smartscape.f5_ltm_virtual_server`}'
```

For seasonal, swap the analyzer name and replace `numberOfSignalFluctuations` with `tolerance: 4`.

## Verification

1. `extension.yaml` parses; `alertTemplates:` validates against `alert.templates.schema.json`. If no schema bundle was available, say so and list the checks that did not run.
2. Every metric key in a `query` exists in the plan table and `extension.yaml` `metrics:` (plan table alone for metadata extensions) or is a `_count` / `_sum.count` derivation of a `histogram` row; no base histogram key, no `_bucket.count`.
3. `dt.smartscape_source.id` is a `dt.smartscape.*` field of a pipeline `nodeType` (or of the built-in `dt.smartscape.k8s_cluster` / `dt.smartscape.k8s_node` for a metric the pipeline does not extract a node from) and is in `by:{...}`. `dt.source_entity` appears only on `Both`, matches an Entity Model type, is in `by:{...}` and is confirmed on the alerted series on a tenant. A `Platform` query holds no `dt.entity.*` key.
   - On scraped Kubernetes series a current tenant has no `dt.entity.kubernetes_cluster`, so a `dt.source_entity` built from it renders empty. Group by `dt.smartscape.k8s_cluster` and bind with `dt.smartscape_source.id` instead; see [topology-platform](topology-platform.md#kubernetes-dimensions-on-scraped-series).
   - Bind an alert on a pipeline node to that node's field only when the series carry it before the pipeline (check on a tenant). Otherwise group by `dt.smartscape.k8s_cluster` plus the dimension that identifies the part (for example `namespace`) and bind to the cluster until the node field is confirmed.
4. Every `{dims:...}` and `by:{...}` dimension is carried by the alerted metric.
5. `interval:1m` present, no `from:`/`to:`; integer `threshold` and `numberOfSignalFluctuations`; `violatingSamples <= slidingWindow`; analyzer name is one of the three above; `event.type` from the list.
6. Template `title` values are unique.

## Rules

- A handful of critical templates, never one per metric; thresholds from the plan.
- Platform names only in `alertTemplates:`; no classic JSON files for a `Platform` target.
