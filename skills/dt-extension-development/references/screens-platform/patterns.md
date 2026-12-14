# Common screen visualization patterns

Visualizations that recur across many extensions: parent-entity references, state columns, series colors and sparklines. Each pattern is general-purpose; examples use DB2 only as illustration. Tab layout, chart choice and the schema rules are in [screens-platform](../screens-platform.md), which wins where the two differ.

## Contents
- [Parent entity reference in the properties metadata tab](#parent-entity-reference-in-the-properties-metadata-tab)
- [Adding state/status columns to inventory screens](#adding-statestatus-columns-to-inventory-screens)
- [Coloring metric series in TIMESERIES_CHART](#coloring-metric-series-in-timeseries_chart)
- [Embedding a sparkline (microChartV2) in a dql-table column](#embedding-a-sparkline-microchartv2-in-a-dql-table-column)

> For linking to related entities in a tab (`traverse`), see `convert-classic.md` → Related-entities tab using traverse. For the entity-ID / `toSmartscapeId()` primitives used below, see `fix-queries.md`.

---

## Parent entity reference in the properties metadata tab

**Context:** Entity detail screens include a `metadata` tab showing key-value properties for the current entity. For child entities (e.g. a database member belonging to an instance, or a tablespace belonging to a member), add the parent entity's smartscape ID so the metadata component renders it as a clickable entity link.

### Step 1 — Discover the parent relationship

Run via `mcp__dynatrace-mcp__execute-dql`:
```dql-template
smartscapeNodes <CHILD_NODE_TYPE>
| limit 1
| fieldsAdd references
```

The `references` field is a record where each key is `<edge_type>.<parent_node_type_lowercase>` and the value is an array of parent smartscape IDs. For example:
```json
"references": {
  "runs_on.db_instance_db2": ["DB_INSTANCE_DB2-XXXX"]
}
```

This pattern is for a Properties query that selects its fields explicitly. The canonical query in [screens-platform](../screens-platform.md#metadata-element-properties-tab) (`fieldsFlatten references`, then `fieldsRemove`) keeps the reference fields without it.

If `references` is empty or the parent is absent, the entity has no statically stored parent — use the `smartscapeEdges` subquery pattern instead (see `fix-queries.md` → Pattern B).

### Step 2 — Update the properties query

Move the `filter` before any `fieldsAdd`, then extract the parent ID and include it in the final `fields {}` select. Name the alias after the **edge type** (e.g. `runs_on`), not a generic name like `parentEntity`.

```dql-snippet
// Before — filter placed after fields {} which drops references from scope
smartscapeNodes DB_DATABASE_MEMBER_DB2
| fields { id, db.instance.name, ..., dt.security_context }
| filter id == toSmartscapeId($(entityId))

// After — filter first, then extract parent from references
smartscapeNodes DB_DATABASE_MEMBER_DB2
| filter id == toSmartscapeId($(entityId))
| fieldsAdd runs_on = references[`runs_on.db_instance_db2`][0]
| fields { id, db.instance.name, ..., dt.security_context, runs_on }
```

**Rules:**
- `filter` must come before `fieldsAdd` — a preceding `fields {}` drops `references` from scope.
- Backtick-quote the references key in DQL: `` references[`runs_on.db_instance_db2`][0] ``.
- Use `[0]` — the array always has one element for a 1:1 parent relationship.
- The field type is `smartscape_id` — the `metadata` component renders it as a clickable entity link automatically.
- Skip this pattern for top-level entity types that have no parent.

**DB2 reference:**

| Entity type | `references` key | Alias |
|---|---|---|
| `DB_DATABASE_MEMBER_DB2` | `runs_on.db_instance_db2` | `runs_on` |
| `DB_TABLESPACE_DB2` | `runs_on.db_database_member_db2` | `runs_on` |

---

## Adding state/status columns to inventory screens

**Context:** Inventory screens can display metric-derived state values in the health perspective by adding entries to the `lookups` array of `dqlQuery`. Status values come from metric **dimensions** (not node attributes), so they cannot be fetched via `fieldsAdd` in the main `smartscapeNodes` query — a `lookups` entry is required.

### How to identify state/status metrics

In `extension.yaml`, a metric is a good candidate for a health-view status column if ALL of the following are true:
1. `metadata.unit: State` — indicates an enumerated state value.
2. The metric value is `value: const:1` — the actual state string lives in a dimension, not the numeric value.
3. There is a companion dimension key that holds the state string (e.g. `db2_status`, `tbsp_state`, `db2.db_status`).

To find candidates for a given entity type, scan `extension.yaml` for `unit: State` near the entity's `sourceEntityType`, or search for `value: const:1` in the monitoring query blocks. Never use a metric whose value is a real measurement (e.g. `value: col:SOME_COUNT`) — those belong in a metrics chart, not a status column.

Example pattern in `extension.yaml` (DB2 instance status shown as illustration):
```yaml
- subgroup: instance
  query: SELECT DB2_STATUS FROM TABLE(MON_GET_INSTANCE(-1)) WITH UR
  dimensions:
    - key: db2_status        # ← holds the state string ("ACTIVE", "INACTIVE")
      value: col:DB2_STATUS
  metrics:
    - key: db2.db2_status
      value: const:1         # ← always 1; the real value is the dimension above
```
The signals to look for in any extension are the same: a `unit: State` metric, a `value: const:1`, and a companion dimension that holds the actual enum string.

### Lookup structure in inventory screen JSON

Metric lookups go in the `lookups` array of `dqlQuery` — **not** in `additionalCommands`. Each custom lookup object has four fields:

| Field | Value |
|---|---|
| `"query"` | Timeseries DQL fetching the status dimension, using `scalar:true` to avoid returning an array |
| `"sourceField"` | `"id"` — the smartscape node ID from the main `smartscapeNodes` query |
| `"lookupField"` | The smartscape entity dimension in the timeseries `by:{}`, backtick-quoted in the JSON string |
| `"fields"` | Array of dimension names to bring into the result — **no** backticks in the JSON array values |

Derive `lookupField` from the smartscape node type by lowercasing it and prepending `dt.smartscape.`:
`DB_INSTANCE_DB2` → `` "`dt.smartscape.db_instance_db2`" ``

```json
{
  "query": "timeseries avg(db2.db2_status, scalar:true), by:{db2_status, `dt.smartscape.db_instance_db2`}",
  "sourceField": "id",
  "lookupField": "`dt.smartscape.db_instance_db2`",
  "fields": [
    "db2_status"
  ]
}
```

**Dotted dimension names:** If the dimension key contains a dot (e.g. `db2.db_status`), it needs backticks inside the DQL `by:{}` string — but **no** backticks in the JSON `"fields"` array or in the column `"field"` property:
```json
{
  "query": "timeseries avg(db2.db_status, scalar:true), by:{`db2.db_status`, `dt.smartscape.db_database_member_db2`}",
  "sourceField": "id",
  "lookupField": "`dt.smartscape.db_database_member_db2`",
  "fields": ["db2.db_status"]
}
```

### Column definition

Add a column entry scoped to the `health` perspective. `defaultColumn` stays `false`: `true` is valid only when `perspectives` covers every perspective the table defines ([screens-platform](../screens-platform.md#dql-table)).

```json
{
  "id": "db2_status",
  "field": "db2_status",
  "displayName": "DB2 Status",
  "sortable": true,
  "defaultColumn": false,
  "perspectives": [
    "health"
  ]
}
```

- `"id"` and `"field"` match the value in the lookup's `"fields"` array (no backticks).
- Place this column after the `CUSTOM_ALERTS_COLUMN` entry, before the metadata-only columns.
- Do not add a `"type"` override — the default string rendering works correctly for state values.

For each state/status metric in the extension, repeat the lookup pattern above: find the metric key and its companion dimension in `extension.yaml`, then build the `query`, `lookupField`, and `fields` values accordingly.

---

## Coloring metric series in TIMESERIES_CHART

**Context:** Charts in entity detail screens can apply explicit colors to series using the `metrics` block inside `visualization`. This is used for "bad" metrics (failed statements, deadlocks, lock waits) to render them red, and for state/status metrics to color each state value distinctly. Status levels, tokens and palettes: [visual-design](../visual-design.md).

### Single-metric chart — direct color on metric key

For charts with one series, add a `metrics` entry keyed by the DQL alias and set `color` directly:

```json
"visualization": {
  "type": "TIMESERIES_CHART",
  "variant": "bar",
  "metrics": {
    "count": {
      "seriesType": "bar",
      "color": "var(--dt-colors-charts-rainbow-red-default, #c41425)"
    }
  }
}
```

### Multi-metric chart — color per series key

For charts with multiple aliases, each key in `metrics` is the DQL alias:

```json
"metrics": {
  "lock_wait_time": { "seriesType": "bar", "color": "var(--dt-colors-charts-rainbow-red-default, #c41425)", "alias": "Lock Wait Time" },
  "lock_timeouts":  { "seriesType": "bar", "color": "var(--dt-colors-charts-rainbow-red-default, #c41425)", "alias": "Lock Timeouts" }
}
```

### State/status charts — color per state value using `seriesOverrides`

When `| fieldsAdd metricName = <dimension>` is appended to the DQL (see `fix-queries.md` → state/status charts), the state value (e.g. `"ACTIVE"`) becomes the series name. `seriesOverrides` entries match by `name` against that dimension value. **Write the `color` as `var(--token, #hex)`** so the colour comes from the design system. A plain hex also rendered correctly in a tenant test (state series coloured identically with both forms), so a plain hex is not a defect, only a fixed colour outside the design system.

```json
"metrics": {
  "series.db2_status": {
    "seriesType": "bar",
    "seriesOverrides": [
      { "name": "ACTIVE",   "color": "var(--dt-colors-charts-status-ideal-default, #00bb7b)" },
      { "name": "INACTIVE", "color": "var(--dt-colors-charts-rainbow-red-default, #c41425)" }
    ]
  }
}
```

### `var()` color syntax

In screen JSON, `var(--token, #hex)` is the token plus its hex. Keep both at the same status level and use the hex from [visual-design](../visual-design.md#status-levels), so the two never disagree. Tested on a tenant (all rendered the intended colours): `metrics.<alias>.color` as plain hex and as `var()`, and `seriesOverrides` colours as plain hex and as `var()`. With the legend shown (`globalProperties.hideLegend: false`), the legend dots matched the bars in both forms. Not tested: a deliberately mismatched token and hex, so which half of `var(--token, #hex)` paints the legend dot is unknown; keeping the two at the same level avoids the question.

**Mapping dimension values to tokens**

Read the value's meaning, not the dimension name, and use the five status levels from [visual-design](../visual-design.md#status-levels):

| Level | Token | Legend dot hex |
|---|---|---|
| Ideal (running, healthy) | `--dt-colors-charts-status-ideal-default` | `#00bb7b` |
| Good (in progress, informational) | `--dt-colors-charts-status-good-default` | `#006ae5` |
| Neutral (inactive, unknown) | `--dt-colors-charts-status-neutral-default` | `#36383a` |
| Warning (degraded, pending) | `--dt-colors-charts-status-warning-default` | `#d7b43b` |
| Critical (failed, down) | `--dt-colors-charts-status-critical-default` | `#d40036` |

Rainbow and grey tokens for states the levels cannot separate: [visual-design](../visual-design.md#mapping-a-state-value-to-a-level).

---

## Embedding a sparkline (microChartV2) in a dql-table column

**Context:** A `dql-table` column can display a bar or line sparkline alongside a numeric value using the `microChartV2` cell renderer. The renderer requires the field to be shaped as `{ timeseries: number[], lastValue: number }` — a plain array is not sufficient.

### DQL query structure

Three timeseries expressions are needed for the same metric:

```dql-template
timeseries scalar_field=avg(my.metric, scalar:true),
           trending_field=max(my.metric, scalar:false),
by:{dimension}, filter:{`dt.smartscape.<node_type>`==toSmartscapeId($(entityId))}, union:true
| fieldsAdd trending_field=record(timeseries=trending_field, lastValue=scalar_field)
| fields dimension, scalar_field, trending_field
```

- `scalar:true` — collapses the timeseries to a single value per row (for numeric columns).
- `scalar:false` on `max()` — returns the full timeseries array (for the sparkline).
- `| fieldsAdd ... record(timeseries=..., lastValue=...)` — reshapes the array into the object shape `microChartV2` reads; the scalar field is the number shown beside the chart. The key for that scalar is `lastValue` here but `value` in the [screens-platform](../screens-platform.md#dql-table) lookup example, and neither is confirmed in the product documentation: render it on a tenant and say in the report which key worked.
- `| fields` — explicitly selects output fields; `interval` and `timeframe` are **not** required by the renderer and can be omitted.

### Column definition

```json
{
  "id": "trending_field",
  "field": "trending_field",
  "displayName": "My metric",
  "widthType": "pixels",
  "widthValue": 200,
  "sortable": false,
  "cellRenderer": {
    "type": "microChartV2",
    "variant": "bar"
  }
}
```

**Rules:**
- `cellRenderer.type` must be `"microChartV2"` — not `"sparkline"` (that is a different, non-functional renderer).
- `"variant"` accepts `"bar"`, `"line"`, or `"area"`.
- Column `"type"` can be omitted or set to `"sparkline"` — the linter accepts both.
- Use `"widthType": "pixels"` with at least `"widthValue": 200` — `"auto"` makes the column too narrow for the chart to be visible.
- `sortable: false` — the field is a record object, not a scalar, so sorting is not meaningful without a custom sort DQL.

### Common mistakes

| Mistake | Symptom | Fix |
|---|---|---|
| `cellRenderer.type: "sparkline"` | No chart rendered | Use `"microChartV2"` |
| `"type": "sparkline-bar"` on column | Linter rejects or ignores | Use `"sparkline"` or omit `type` |
| `"widthType": "auto"` | Chart is a tiny 1–2px sliver | Set `"widthType": "pixels"`, `"widthValue": 200` |
| Plain array field (no `record()`) | No chart rendered | Wrap with `fieldsAdd field=record(timeseries=field, lastValue=scalar)` |
| Including `interval`/`timeframe` columns | Unnecessary noise | Omit — renderer does not require them |

## Optional columns: fall back, never show blank

A column or filter that reads a field set only when the source series carry a dimension (for example `k8s.cluster.name`) shows blank for tenants without it. Coalesce it with the field that is always present, and test the DQL on a tenant:

```dql
smartscapeNodes ETCD_MEMBER
| fieldsAdd `k8s.cluster.name` = coalesce(`k8s.cluster.name`, toString(kubernetes_cluster_id))
```

Keep the raw id as its own labelled field in the Properties tab (`Kubernetes cluster ID`) so the name and the id are both visible.
