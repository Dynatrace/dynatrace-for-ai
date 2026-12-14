# Alerts: classic


When run as a subagent, follow the phase 6 rules in [SKILL.md](../SKILL.md): edit only the blocks and files this reference's step owns, and where a question is unresolved apply the stated default and report it as an assumption.

Builds classic metric-event JSON files in `extension/alerts/`, registered under `alerts:` in `extension.yaml`. Prerequisites: a plan with `### Metrics by Feature Set`, `### Entity Model`, `### Deployment Target`; datasource and topology steps done (metrics block and classic `topology:` types exist; a metadata extension may have no `metrics:` block, then the plan table is the only source). Also holds the rules shared by both targets; [alerts-platform.md](alerts-platform.md) covers `alertTemplates:`.

## Scope and shared rules

- Alerts are a few critical conditions, not coverage. Bundle only generic conditions any user would want (availability, saturation, error rate); operators add the rest. Never invent metrics or thresholds: alert only on metrics in the plan table (and in `extension.yaml` `metrics:`), using the plan's recommended aggregation and threshold, read per [the Threshold column](#the-plans-threshold-column).
- `Classic` builds JSON files; `Platform` builds `alertTemplates:` only; `Both` builds both. The plan decides, never `minDynatraceVersion`.
- Histogram rows: the base key has no data. Alert on `<key>_count` or `<key>_sum.count` (keep the `.count`); never on `<key>_bucket.count`. Rules in [metrics](metrics.md).
- Arithmetic in a classic alert needs an existing `func:<key>` metric (for example `func:<base key>.avg`, whose `metadata.unit` is the alert `unit`). If none exists, alert on `_count` / `_sum.count` or tell the user the calculated metric is missing; do not declare it here. Platform can divide inline in DQL.
- Do not validate classic files against any schema, including `metric-events.schema.json`: that schema describes the converted output (`queryDefinition` / `modelProperties` / `eventTemplate`) with a different enum set, and "fixing" files to match it breaks them.

## The plan's Threshold column

The plan states the alert decision per metric row; do not re-ask what it states.

| Plan cell | Alert |
|---|---|
| `> N (AGG)` / `< N (AGG)` | Static threshold `N`, `alertCondition` `ABOVE` / `BELOW`, aggregation `AGG` |
| `—` | Baseline model: classic `AUTO_ADAPTIVE_BASELINE`; platform `AutoAdaptiveAnomalyDetectionAnalyzer` (seasonal only on platform, and only if the plan says so) |
| `none` or empty | No alert |
| `unknown` | No alert; the plan lists it under Open Questions, so repeat it in the report |

`AGG` is one of `AVG`, `MIN`, `MAX`, `SUM`, `COUNT`, `MEDIAN`. Classic: `aggregationType: AGG`. Platform: the matching DQL function (`avg`, `min`, `max`, `sum`, `count`, `median`) in the `timeseries` query. `N` is in the metric's declared unit; platform has further limits on it ([alerts-platform](alerts-platform.md#analyzers)). A `—` row carries no `AGG`: use `AVG` for a gauge and `SUM` for a count or a histogram's derived `_count` / `_sum.count` series, and list the choice under "Assumptions" in the phase summary. A cell in any other form is a plan defect: report it and build no alert for that row.

## Registration

```yaml
alerts:
  - path: alerts/high-memory.json
  - path: alerts/connection-failure.json
```

Every file under `extension/alerts/` is registered, and every entry has a file. The framework converts each file to a `builtin:anomaly-detection.metric-events` object on activation.

## File structure

One metric event object per file.

| Field | Req | Notes |
|---|---|---|
| `metricId` | one of | Metric key; the default choice |
| `metricSelector` | one of | Metric selector expression, for conditions read from dimension values (state changes, e.g. `...state:min:filter(and(eq("failover.state","active(4)")))`) |
| `name` | yes | Display name |
| `description` | yes | Alert body; supports placeholders |
| `aggregationType` | yes, also with a `metricSelector` | `OTHER`, `VALUE`, `OF_INTEREST`, `MAX`, `P90`, `MEDIAN`, `SUM`, `OTHER_RATIO`, `OF_INTEREST_RATIO`, `COUNT`, `AVG`, `MIN` |
| `severity` | yes | `AVAILABILITY`, `CUSTOM_ALERT`, `ERROR`, `PERFORMANCE`, `RESOURCE_CONTENTION` |
| `monitoringStrategy` | yes | Detection model |
| `primaryDimensionKey` | yes | `dt.entity.` + the full classic entity type exactly as `topology:` declares it (`dt.entity.f5:virtualserver`); nothing appended |

`P90` is a rollup over the selected series, not a bucket-derived percentile. If a file carries top-level copies of strategy fields, they must equal their `monitoringStrategy` counterparts.

## monitoringStrategy

`type`: `STATIC_THRESHOLD` (default) or `AUTO_ADAPTIVE_BASELINE`. Classic has no seasonal model; use `AUTO_ADAPTIVE_BASELINE` or raise it.

| Field | Type | Range | Default | Notes |
|---|---|---|---|---|
| `alertCondition` | string | `ABOVE`, `BELOW` | `ABOVE` | |
| `alertingOnMissingData` | boolean | | `false` | Classic spelling (platform: `alertOnMissingData`) |
| `violatingSamples` | integer | 1-60 | 3 | Must be <= `samples` |
| `samples` | integer | 3-60 | 5 | Sliding window in minutes |
| `dealertingSamples` | integer | 3-60 | 5 | |
| `threshold` | number | | | `STATIC_THRESHOLD` only, in the metric's native unit |
| `unit` | string | | | `STATIC_THRESHOLD` only; the unit of the alerted metric (examples use `UNSPECIFIED`, `STATE`) |
| `numberOfSignalFluctuations` | float | 0-10 | 1 | `AUTO_ADAPTIVE_BASELINE` only; higher means a wider band, fewer alerts |

`AUTO_ADAPTIVE_BASELINE` learns normal behaviour: no `threshold`, no `unit`.

### Naming trap

The bundled-file values are `AUTO_ADAPTIVE_BASELINE` and the keys above. The converted-output names `AUTO_ADAPTIVE_THRESHOLD`, `SEASONAL_BASELINE`, `signalFluctuation`, `PERCENTILE90`, `SLOWDOWN`, `RESOURCE` must not appear anywhere under `extension/alerts/`; they break conversion on activation. Likewise no `slidingWindow`, `alertOnMissingData`, or other platform names.

## Examples

Static threshold (metric selector, availability):

```json
{
  "metricSelector": "sql-server.uptime:splitBy(\"dt.entity.sql:sql_server_instance\")",
  "name": "SQL Server is unreachable",
  "description": "The {metricname} value of {severity} was {alert_condition} threshold of {threshold}.",
  "severity": "AVAILABILITY",
  "aggregationType": "MIN",
  "monitoringStrategy": {
    "type": "STATIC_THRESHOLD",
    "samples": 5,
    "violatingSamples": 5,
    "dealertingSamples": 5,
    "alertCondition": "BELOW",
    "alertingOnMissingData": true,
    "threshold": 0.0,
    "unit": "UNSPECIFIED"
  },
  "primaryDimensionKey": "dt.entity.sql:sql_server_instance"
}
```

Auto-adaptive baseline (`metricId`):

```json
{
  "metricId": "com.dynatrace.extension.f5.bigip.virtualserver.stat.vs.usage.ratio1m",
  "name": "F5 LTM - Virtual Server High CPU",
  "description": "Virtual Server {dims:virtualserver.name} on {dims:instance.name} registered high CPU.\n\nThe {metricname} value of {severity} was {alert_condition} {threshold}.",
  "aggregationType": "AVG",
  "severity": "RESOURCE_CONTENTION",
  "monitoringStrategy": {
    "type": "AUTO_ADAPTIVE_BASELINE",
    "samples": 5,
    "violatingSamples": 3,
    "dealertingSamples": 5,
    "alertCondition": "ABOVE",
    "alertingOnMissingData": false,
    "numberOfSignalFluctuations": 1.0
  },
  "primaryDimensionKey": "dt.entity.f5:virtualserver"
}
```

## Placeholders

In `description` (optionally `name`):

| Variable | Resolves to |
|---|---|
| `{alert_condition}` | The configured condition |
| `{entityname}` | Friendly name of the affected entity |
| `{metricname}` | Metric display name |
| `{missing_data_samples}` | Missing-sample count at firing |
| `{severity}` | The metric value that triggered the alert |
| `{threshold}` | Calculated or manual threshold |
| `{violating_samples}` | Violating samples in the window |
| `{dims:key}` | Value of dimension `key` on the triggering data point |

`key` is the dimension name as it appears in the metric data (plan *Dimensions* column): `{dims:instance_id}`, `{dims:host.name}`. Placeholders resolve against the data point, never through the entity, so a colon or `dt.entity.` prefix inside `{dims:...}` is always wrong. Bare `{instance_id}` does not resolve.

## Verification

1. Every file parses: `uv run <skill-dir>/scripts/check.py parse 'extension/alerts/*.json' extension/extension.yaml`.
2. Every `metricId` / `metricSelector` metric exists in the plan table and `extension.yaml` `metrics:` (plan table only if none), or is a `_count` / `_sum.count` derivation of a `histogram` row. No bare histogram base key, no `_bucket.count`.
3. Every `primaryDimensionKey` is `dt.entity.` + an entity type from the plan's `### Entity Model`, verbatim.
4. Every `{dims:...}` names a dimension the alerted metric carries.
5. `violatingSamples <= samples`; no `threshold`/`unit` on `AUTO_ADAPTIVE_BASELINE`; no converted-output enum names; `threshold` in the metric's native unit.
6. Files and `alerts:` entries match one-to-one (not applicable when the registration is generated).

## Rules

- A handful of critical alerts, never one per metric; thresholds come from the plan.
- Classic names only in classic files; platform names only in `alertTemplates:`.
