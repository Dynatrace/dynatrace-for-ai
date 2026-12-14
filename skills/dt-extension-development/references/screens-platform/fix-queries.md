# Fixing DQL errors in screen files

Fix broken queries in `*.screen.json` files, especially the recurring errors left behind by an automated classic-to-platform screen conversion. These are the reusable DQL primitives that [convert-classic](convert-classic.md) and [patterns](patterns.md) build on.

Apply the matching fix below. Investigate before replacing: the correct DQL depends on how the relationship is stored in the entity graph. Use `mcp__dynatrace-mcp__execute-dql` to confirm fields and edges, then verify the fix as described next.

## Verifying a query

After writing or fixing a query, before moving on:

1. Run it with `mcp__dynatrace-mcp__execute-dql` against the tenant.
2. Confirm the row count and entity IDs match what the original screen returned.
3. If it errors, diagnose with `mcp__dynatrace-mcp__explain-dql`. To write one from scratch use `mcp__dynatrace-mcp__create-dql`; for DQL syntax unrelated to screens see `dt-dql-essentials`.

0 rows with no error usually means a wrong edge type, a `dt.entity.*` field where a `dt.smartscape.*` field is required, or a raw-string comparison against a `smartscape_id` field. With no tenant, say the DQL was not run.

## Contents
- [Replace classicEntitySelector with Smartscape DQL](#replace-classicentityselector-with-smartscape-dql)
- [`$(entityId)` quoting inside `toSmartscapeId()`](#entityid-must-not-be-quoted-inside-tosmartscapeid)
- [`dt.entity.*` IDs in `record()` calls and field references](#dtentity-ids-in-record-calls-and-field-references)
- [Duplicate metric aliases (`FIELD_SPECIFIED_TWICE`)](#duplicate-metric-aliases-in-timeseries-multi-metric-commands)
- [Chart legend shows metric alias instead of dimension value](#chart-legend-shows-metric-alias-instead-of-dimension-value)
- [`classicEntitySelector` self-filter on a timeseries dimension](#classicentityselector-self-filter-on-a-timeseries-dimension)
- [State/status charts missing `| fieldsAdd metricName`](#statestatus-metric-charts-missing--fieldsadd-metricname)
- [Entity names showing as raw IDs in dql-table columns](#entity-names-showing-as-raw-ids-in-dql-table-columns)

---

## Replace classicEntitySelector with Smartscape DQL

**Problem:** `filter in (id, classicEntitySelector("type(...),fromRelationships.isChildOf(...)"))` is deprecated.

**Step 1 — Discover the relationship type** (run via `mcp__dynatrace-mcp__execute-dql`):
```dql-template
smartscapeNodes <NODE_TYPE>
| limit 1
| fieldsAdd references
```
- If the parent entity ID appears in `references[`<edge>.<parent_type>`]` → use **Pattern A**.
- If not → use **Pattern B** to find the correct edge type.

### Pattern A — `references` field (preferred for static/forward edges)

Use when the parent entity is stored in the child node's `references` field (e.g. `runs_on`, `is_part_of`).

```dql-template
// Before
smartscapeNodes DB_DATABASE_MEMBER_DB2
| filter in (id, classicEntitySelector("type(sql:db2_database_member),fromRelationships.isChildOf(type(sql:db2_instance),entityId(CUSTOM_DEVICE-XXXX))"))

// After
smartscapeNodes DB_DATABASE_MEMBER_DB2
| filter references[`runs_on.<parent_node_type_lowercase>`][0] == toSmartscapeId($(entityId))
```

**Rules:**
- `references` keys: `<edge_type>.<target_type>` — both lowercase, dot-separated, backtick-quoted.
- Always returns an array — use `[0]` for 1:1 relationships.
- Do **not** quote `$(entityId)` — `toSmartscapeId()` takes it unquoted.

### Pattern B — `smartscapeEdges` subquery (for dynamic or reverse edges)

First verify the edge type exists via `mcp__dynatrace-mcp__execute-dql` — wrong edge types return 0 records with no error:
```dql
smartscapeEdges "*"
| filter source_type == "<CHILD_TYPE>" or target_type == "<CHILD_TYPE>"
| dedup type, source_type, target_type
```

```dql-template
// After
smartscapeNodes <CHILD_TYPE>
| filter id in [smartscapeEdges "<edge_type>"
                | filter target_id == toSmartscapeId($(entityId))
                | fields source_id]
```

**Rules:**
- `smartscapeEdges` field names are `source_id` and `target_id` — **not** `source`/`target`.
- If the edge query returns 0 records, the edge type is wrong — fall back to Pattern A.

---

## `$(entityId)` must not be quoted inside `toSmartscapeId()`

**Problem:** `toSmartscapeId("$(entityId)")` → `"The parameter has to be a smartscape id, but was a string."`

```dql-snippet
// Wrong
filter id == toSmartscapeId("$(entityId)")

// Correct
filter id == toSmartscapeId($(entityId))
```

---

## `dt.entity.*` IDs in `record()` calls and field references

**Problem:** `dimension="dt.entity.sql:db2_database_member"` or similar `dt.entity.*` strings appear in `record()` calls, field comparisons, or `filter` clauses. These are legacy classic entity type IDs — smartscape queries require `dt.smartscape.*` IDs instead.

The classic `dt.entity.sql:<type>` format does **not** work for smartscape entity linking. Using it in a `record()` `dimension` field produces entity links that the UI cannot resolve. Using it in a `filter` comparison silently returns 0 results.

**How to identify:** Search the screen file for the string `dt.entity` — any occurrence is a candidate for replacement.

```json
// Wrong — classic entity type ID in record() dim
"member.record = record(entityId=id, displayName=name, dimension=\"dt.entity.sql:db2_database_member\")"

// Correct — smartscape entity type ID
"member.record = record(entityId=id, displayName=name, dimension=\"dt.smartscape.db_database_member_db2\")"
```

```dql-snippet
// Wrong — filtering by classic entity field
| filter `dt.entity.sql:db2_instance` == "$(entityId)"

// Correct — filtering by smartscape field with toSmartscapeId()
| filter `dt.smartscape.db_instance_db2` == toSmartscapeId($(entityId))
```

**Conversion rules:**

The `dt.smartscape.<node_type>` ID is derived from the **node type** (the string used in `smartscapeNodes`), lowercased:

| Classic `dt.entity.*` ID | Smartscape `dt.smartscape.*` ID | Node type |
|---|---|---|
| `dt.entity.sql:db2_instance` | `dt.smartscape.db_instance_db2` | `DB_INSTANCE_DB2` |
| `dt.entity.sql:db2_database_member` | `dt.smartscape.db_database_member_db2` | `DB_DATABASE_MEMBER_DB2` |
| `dt.entity.sql:db2_tablespace` | `dt.smartscape.db_tablespace_db2` | `DB_TABLESPACE_DB2` |

**General conversion pattern:** `dt.entity.sql:<name>` → lowercase the `<name>`, replace `:` with `.`, then confirm the node type via:
```dql-template
smartscapeNodes <NODE_TYPE>
| limit 1
| fieldsAdd id
```
The `id` field returns a value like `SMARTSCAPE_CUSTOM_DEVICE-XXXX` — the matching `dt.smartscape.*` key is always the node type lowercased.

**When `dt.entity` appears in a filter comparison**, also fix the comparison pattern (see the `$(entityId)` quoting fix above) — the field type is `smartscape_id`, not a plain string, so `==` with `toSmartscapeId($(entityId))` is required.

---

## Duplicate metric aliases in `timeseries` multi-metric commands

**Problem:** `FIELD_SPECIFIED_TWICE` — The field `count` would be created twice in the same command. Occurs when a UA screen was converted using a generic `count=sum(...)` alias for every metric in a multi-metric `timeseries` block.

```dql-snippet
// Wrong — all four metrics collide on the alias "count"
timeseries {
  count=sum(db2.total_app_commits.count),
  count=sum(db2.int_commits.count),
  count=sum(db2.total_app_rollbacks.count),
  count=sum(db2.int_rollbacks.count)
},
by:{`dt.smartscape.db_instance_db2`}
```

```dql
// Correct — each metric gets a unique, descriptive alias
timeseries {
  total_app_commits=sum(db2.total_app_commits.count),
  int_commits=sum(db2.int_commits.count),
  total_app_rollbacks=sum(db2.total_app_rollbacks.count),
  int_rollbacks=sum(db2.int_rollbacks.count)
},
by:{`dt.smartscape.db_instance_db2`}
```

**Rules:**
- Every alias in a `timeseries { }` block must be unique within that command.
- Derive the alias from the metric name — strip the common prefix/suffix (e.g. `db2.` and `.count`) and use the remainder: `db2.rows_read.count` → `rows_read`.
- After renaming, update the `visualization.metrics` object in the chart definition — the keys must match the new alias names. Also update any `alias` display strings as needed.
- Check **all charts** in the screen file for this pattern, not just the one that errored — conversions typically apply the same generic alias across multiple charts.

**Example (DB2):** A Transactions chart with four metrics all aliased to `count` would be renamed to `total_app_commits`, `int_commits`, `total_app_rollbacks`, `int_rollbacks`. Apply the same derivation for any extension — strip the common metric prefix/suffix and use the distinguishing remainder.

---

## Chart legend shows metric alias instead of dimension value

**Problem:** A `TIMESERIES_CHART` that splits by a dimension (e.g. `by:{disk}`, `by:{group}`) shows the same label for every series — the metric alias — instead of the dimension value (e.g. the disk name or group name). For example, a chart with `by:{disk}` and two metrics shows:

```
Read   ← disk1
Read   ← disk2
Write  ← disk1
Write  ← disk2
```

**Root cause:** A `metrics.alias` in the `visualization` block completely replaces the full series label, including the dimension value. Every series for the same metric gets an identical label regardless of which dimension value it represents.

**Fix — two steps, applied together:**

### Step 1: Remove `metrics.alias` from dimension-split charts

Any chart that uses `by:{<dimension>}` must not have an `alias` in its `visualization.metrics` block. Without the alias, the renderer uses the dimension value as the series label.

```json
// Before — alias overrides dimension value in legend
"visualization": {
  "type": "TIMESERIES_CHART",
  "variant": "line",
  "metrics": {
    "disk_read": { "alias": "Read" },
    "disk_write": { "alias": "Write" }
  }
}

// After — no metrics block; dimension value appears in legend
"visualization": {
  "type": "TIMESERIES_CHART",
  "variant": "line"
}
```

### Step 2: Split multi-metric dimension charts into separate single-metric charts

If a chart has **more than one metric** AND splits `by:{<dimension>}`, removing the alias alone is not enough — a single chart cannot display dimension values cleanly across multiple metrics simultaneously. Split it into one chart per metric.

```json
// Before — one chart, two metrics, one dimension
{
  "id": "disks-chart-0",
  "displayName": "Disk I/O",
  "dqlQuery": "timeseries disk_read=sum(ext.disk_read),disk_write=sum(ext.disk_write),by:{disk},filter:{...}",
  "visualization": {
    "type": "TIMESERIES_CHART",
    "variant": "line",
    "metrics": {
      "disk_read":  { "alias": "Read" },
      "disk_write": { "alias": "Write" }
    }
  }
}

// After — two charts, one metric each, no alias
{
  "id": "disks-chart-0",
  "displayName": "Disk reads",
  "dqlQuery": "timeseries disk_read=sum(ext.disk_read),by:{disk},filter:{...}",
  "visualization": { "type": "TIMESERIES_CHART", "variant": "line" }
},
{
  "id": "disks-chart-0b",
  "displayName": "Disk writes",
  "dqlQuery": "timeseries disk_write=sum(ext.disk_write),by:{disk},filter:{...}",
  "visualization": { "type": "TIMESERIES_CHART", "variant": "line" }
}
```

**Rules:**
- Any chart with `by:{<non-smartscape-dimension>}` — i.e. a user-data dimension like `disk`, `mount`, `group`, `interface` — must have no `metrics.alias` block.
- `metrics` blocks used only for `color` or `seriesOverrides` (not `alias`) are safe to keep — only `alias` causes the problem.
- After splitting, assign a unique `id` to each new chart (e.g. append `b`, `c`) and a descriptive `displayName`.
- Update `defaultVisibleChartsNumber` on the parent `chart-group` to match the new chart count.
- Single-metric charts with `by:{<dimension>}` and no `metrics` block are already in the correct state — no change needed.

**How to audit:** For every `chart-group` in the file, grep for `"alias"` inside any `visualization.metrics` block. If that chart also has `by:{...}` in its DQL and the dimension is not a `dt.smartscape.*` field, the alias must be removed and the chart split if it has multiple metrics.

---

## `classicEntitySelector` self-filter on a timeseries dimension

**Problem:** A `timeseries` query groups `by:{..., `dt.smartscape.<entity_type>`}` and then filters the results to match the current entity using `classicEntitySelector("type(...),entityId(...)")`. This is a self-reference filter, not a parent-child relationship.

```dql-snippet
// Before
timeseries ..., by:{bp_name, `dt.smartscape.db_database_member_db2`}
| filter in(`dt.smartscape.db_database_member_db2`, classicEntitySelector("type(sql:db2_database_member),entityId($(unquotedEntityId))"))

// After
timeseries ..., by:{bp_name, `dt.smartscape.db_database_member_db2`}
| filter `dt.smartscape.db_database_member_db2` == toSmartscapeId($(entityId))
```

**Rules:**
- The dimension field name (e.g. `` `dt.smartscape.db_database_member_db2` ``) must match exactly what is in the `by:{}` clause.
- Use `==` (equality), not `in(...)` — the result of `toSmartscapeId($(entityId))` is a single ID, not a set.
- Do **not** quote `$(entityId)` — `toSmartscapeId()` takes it unquoted.
- `$(unquotedEntityId)` in the old query → `$(entityId)` in the new query (both refer to the current entity ID; the unquoted variant was only needed inside `classicEntitySelector`'s string argument).

---

## State/status metric charts missing `| fieldsAdd metricName`

**Problem:** A `timeseries` chart groups by a metric's enum/state dimension (e.g. `by:{db2_status,...}`) but the state label doesn't appear in the chart visualization — series names show as raw dimension values or are missing entirely. This happens because state/status metrics store their value as a metric dimension (the enum string like `"ACTIVE"`, `"PEER"`), not as the numeric metric value. Without `| fieldsAdd metricName = <dimension>`, the chart renderer cannot surface the state dimension as named series.

**How to identify state/status metrics:** The metric name alone is not a reliable signal — a metric like `netapp.ontap.node.membership` is a state metric even though its name contains neither "state" nor "status". Use `extension.yaml` as the authoritative source:

1. **`metadata: unit: State`** — the definitive signal. Any metric with this unit is a state metric, regardless of its key name. Search `extension.yaml` for `unit: State` to find all candidates for the entity type you are converting.
2. `value: const:1` — corroborating signal; the actual state string lives in a companion dimension, not the numeric value.
3. Metric key contains `state` or `status` — a helpful hint but not exhaustive; do not rely on it alone.

Always start from `extension.yaml` rather than inferring from the screen file or metric names.

**How to find candidates in the screen file:** For every metric identified as a state metric in `extension.yaml`, find its chart in the screen file and check the `timeseries` DQL. The `by:{}` clause will include a plain dimension name (e.g. `membership`, `db2_status`) that is not a `dt.smartscape.*` field — that dimension is the one that needs `| fieldsAdd metricName`.

```dql-template
// Before — state dimension missing from chart series
timeseries status=avg(ext.entity_status),by:{`ext.entity_status`},filter:{`dt.smartscape.<node_type>`==toSmartscapeId($(entityId))}

// After — state values appear as named series in the chart
timeseries status=avg(ext.entity_status),by:{`ext.entity_status`},filter:{`dt.smartscape.<node_type>`==toSmartscapeId($(entityId))} | fieldsAdd metricName = `ext.entity_status`
```

**Rules:**
- Append `| fieldsAdd metricName = <dimension>` at the end of the DQL, where `<dimension>` is the **dimension field name as it appears in the `by:{}` clause** — not the metric key.
- The dimension name and the metric key often differ in notation: a metric key uses dots (e.g. `db2.db2_status`) while the dimension name may use underscores (e.g. `db2_status`). Always use the form from `by:{}`.
- If the dimension is backtick-quoted in `by:{}` (e.g. `` `ext.entity_status` ``), reference it the same way: `` fieldsAdd metricName = `ext.entity_status` ``.
- Check **all** state/status charts in the file — extensions commonly have multiple (e.g. overall status, HA/replication state, tablespace/pool state).

**Audit checklist — run on every screen file being converted:**
1. Grep for `"color": "#` — a plain hex inside a `seriesOverrides` block renders, but convert it to `var(--token, #hex)` so state colours follow the design status levels (see `patterns.md` → coloring, and [visual-design](../visual-design.md#standardising-state-colours)).
2. For each `timeseries` query that groups `by:{<plain_dimension>, ...}` where `<plain_dimension>` is not a `dt.smartscape.*` field, confirm `| fieldsAdd metricName = <dimension>` is appended.
3. Both fixes go together — a chart with `seriesOverrides` almost certainly also needs `| fieldsAdd metricName`.

---

## Entity names showing as raw IDs in dql-table columns

**Problem:** A `dql-table` column configured to display an entity link (via `record()`) shows the raw entity ID (e.g. `NETAPP_ONTAP_NODE-XXXXXXXX`) instead of a human-readable name. This happens when `record(entityId=<id_field>, displayName=<id_field>, ...)` is called — `record()` displays exactly what you pass as `displayName`, and a raw ID has no name attached.

**Root cause — two scenarios:**

**Scenario A — `smartscapeEdges` lookups:** `smartscapeEdges` carries only `source_id` and `target_id` (raw entity IDs). There is no `name` field on an edge row, so `displayName=target_id` renders the ID.

**Scenario B — `references[...]` field lookups:** A `references[`edge.entity_type`][0]` value is also a raw ID, not a name. Using it directly as `displayName` produces the same symptom.

**Fix:** Before calling `record()`, join with `smartscapeNodes <TYPE> | fields id, name` to resolve the name. Then use `displayName=name`.

### Pattern A — edge-based lookup (smartscapeEdges)

```dql-snippet
// Before — target_id used as displayName, renders as raw ID
smartscapeEdges "runs_on"
| filter source_type == "MY_EXTENSION_VOLUME"
| fieldsAdd svm.record = record(entityId=target_id, displayName=target_id, dimension="dt.smartscape.my_extension_svm")
| fieldsAdd `svm.volume.id` = source_id
| fields `svm.volume.id`, svm.record
```

```dql
// After — join resolves the name before record() is called
smartscapeEdges "runs_on"
| filter source_type == "MY_EXTENSION_VOLUME"
| join [smartscapeNodes MY_EXTENSION_SVM | fields id, name], on: {left[target_id] == right[id]}
| fieldsAdd svm.record = record(entityId=target_id, displayName=name, dimension="dt.smartscape.my_extension_svm")
| fieldsAdd `svm.volume.id` = source_id
| fields `svm.volume.id`, svm.record
```

### Pattern B — references-based lookup

```dql-snippet
// Before — extracted references ID used as displayName, renders as raw ID
smartscapeNodes MY_EXTENSION_CHILD
| fieldsAdd parent_id = references[`instance_of.my_extension_parent`][0]
| fieldsAdd parent.record = record(entityId=parent_id, displayName=parent_id, dimension="dt.smartscape.my_extension_parent")
| fieldsAdd `child.id` = id
| fields `child.id`, parent.record
```

```dql
// After — join resolves the name from the referenced entity type
smartscapeNodes MY_EXTENSION_CHILD
| fieldsAdd parent_id = references[`instance_of.my_extension_parent`][0]
| fieldsAdd `child.id` = id
| join [smartscapeNodes MY_EXTENSION_PARENT | fields id, name], on: {left[parent_id] == right[id]}
| fieldsAdd parent.record = record(entityId=parent_id, displayName=name, dimension="dt.smartscape.my_extension_parent")
| fields `child.id`, parent.record
```

**Rules:**
- `join [...], on: {left[<id_field>] == right[id]}` — left side is the field holding the target entity ID; right side is always `id` from the joined node query.
- Place the `join` **before** the `record()` call so `name` is in scope.
- Place any derived `fieldsAdd` (e.g. extracting the source/child ID as a lookup key) **after** the join to avoid interfering with the join key columns.
- The join fetches `fields id, name` — add any other node attributes needed for additional columns.

**Audit checklist:** Search the screen file for `displayName=` inside any `dqlQuery`. Wherever the right-hand side of `displayName=` is the same variable as `entityId=` (e.g. `displayName=target_id` where `entityId=target_id`), or is extracted from `references[...]`, the name is unresolved — apply this fix.
