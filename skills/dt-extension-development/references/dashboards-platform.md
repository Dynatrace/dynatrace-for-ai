# Dashboards: platform


Builds the platform overview dashboards (`*.dashboard.json` documents in `extension/documents/`, registered under `documents.dashboards:`); requires everything in [dashboards-classic](dashboards-classic.md) (see its Shared rules: deployment target, plan guardrails, histograms, schema scope) plus the topology step's `extension/openpipeline/*.pipeline.json`. The tile, field-type and settings essentials are inlined below; for DQL see the dt-dql-essentials skill. Colours, status and chart choice: [visual-design](visual-design.md). Entity links, count tiles, metric tables and the audit for `dt.entity.*` in an existing dashboard: [entity-links](dashboards-platform/entity-links.md).

## Registration

```yaml
documents:
  dashboards:
    - displayName: "My Extension Overview"
      path: documents/overview.dashboard.json
```

`displayName` required; path pattern `([\w-]+/)?[\w-]+\.dashboard\.json` (suffix mandatory, else rejected). Max **250**. Every file in `extension/documents/` must be listed and vice versa.

## Node type and smartscape field: copy, never derive

The topology step's pipeline JSON is the authority:

```json
{ "id": "extract_instance_node", "type": "smartscapeNode",
  "smartscapeNode": { "nodeType": "MY_INSTANCE", "nodeIdFieldName": "dt.smartscape.my_instance" } }
```

(under `smartscapeNodeExtraction.processors[]` in each `*.pipeline.json`)

- `smartscapeNodes "{NODE_TYPE}"`: `nodeType` verbatim, character for character. Do not re-case, add/strip a prefix, pluralize, or spell it from the plan's entity name. The plan's `### Entity Model` decides which entities get tiles, not the strings.
- `dt.smartscape.*` field: the same processor's `nodeIdFieldName` verbatim when it is already a `dt.smartscape.*` value. If it is a plain source dimension (e.g. `instance_id`), the queryable field is the node type lowercased, underscores kept (`VARNISH_CACHE` -> `dt.smartscape.varnish_cache`). One pipeline can need both rules on different nodes.
- A wrong type returns **0 rows with no error** (reads as "no data yet").
- No pipeline JSON (older/hand-built project): use `metadata.nodeType` of the `*.screen.json` with `"type": "InvExTypeDefinition"`. Neither present: topology is not built; run the topology step first, do not guess.
- Prefer `smartscapeNodes {NODE_TYPE}` over `fetch dt.entity.*` for extension types (classic entities can return nothing in a smartscape-only extension). Classic dimensions and functions (`by: {`dt.entity.*`}`, `entityName()`, `entityAttr()`) still work and stay valid while the metrics carry them; new smartscape extensions will keep some for a while. Where the node has a `dt.smartscape.*` field, group by it and name rows with `getNodeName()`. `check.py dashboard-nodes` does not fail on classic references.

## Document shape

```json
{
  "version": 21,
  "variables": [],
  "tiles": {
    "0": { "type": "markdown",
           "content": "## My Extension\n\n[Configure Extension](/ui/apps/dynatrace.extensions.manager/configurations/com.my.extension/configs)" },
    "1": { "type": "data", "title": "Instances",
           "query": "smartscapeNodes \"MY_INSTANCE\"\n| summarize count()",
           "visualization": "singleValue",
           "visualizationSettings": { "singleValue": { "label": "count()", "recordField": "count()" } } },
    "2": { "type": "data", "title": "Instance Overview",
           "query": "timeseries { clients=avg(`my.extension.connected.clients`) }, by: {`dt.smartscape.my_instance`}\n| fieldsAdd node_name = getNodeName(`dt.smartscape.my_instance`)\n| fieldsAdd node_id = toString(toSmartscapeId(`dt.smartscape.my_instance`))\n| fieldsAdd intent = concat(\"/ui/intent/dynatrace.infraops/view_smartscape_technology_details#{\\\"extensionNodeId\\\":\\\"\", node_id, \"\\\"}\")\n| fieldsAdd node = concat(\"[\", node_name, \"](\", intent, \")\")\n| fieldsAdd Clients = arrayLast(clients)\n| fields node, Clients\n| limit 20",
           "visualization": "table",
           "visualizationSettings": { "table": { "columnTypeOverrides": [ { "id": 1, "fields": ["node"], "value": "markdown", "disableRemoval": false } ] } } }
  },
  "layouts": {
    "0": { "x": 0, "y": 0, "w": 4, "h": 2 },
    "1": { "x": 4, "y": 0, "w": 8, "h": 4 },
    "2": { "x": 0, "y": 2, "w": 24, "h": 6 }
  }
}
```

| Field | Rule |
|---|---|
| `version` | use `21` (value in shipped examples) |
| `variables` | array, often empty |
| `tiles` | **object** keyed by string IDs. `markdown`: `content`. `data`: `title`, DQL `query`, `visualization` (`singleValue` / `table` / `lineChart` / `barChart`), `visualizationSettings`; optional `querySettings`, `davis` |
| `layouts` | object keyed by the **same** IDs (every tile needs one), `{x,y,w,h}` on a 24-column grid |
| `settings`, `annotations` | `settings.gridLayout` is required in practice: `{"gridLayout": {"mode": "responsive", "columnsCount": 24}}`. Without it the layout `x`/`w` values are read against the tenant default column count and tiles misalign. Shipped dashboards use 24 or 40; every `layouts` value must be in the declared count. `"annotations": []`. Do not invent other contents |

A classic-style document (`tiles` array / `dashboardMetadata`) in `extension/documents/` is wrong, and vice versa.

## Standard overview

1. Logo: `markdown` tile with an image (bundled asset or CDN image markdown).
2. Config link: `markdown` linking `/ui/apps/dynatrace.extensions.manager/configurations/{com.vendor.tech}/configs` (skip for metadata extensions).
3. Count tile per node type: `singleValue` with `smartscapeNodes "{NODE_TYPE}" | summarize count()`. Add `| filter status == "running"` only for health-scoped counts the plan asks for, and only on node types confirmed to populate `status` (otherwise reads 0).
4. Per node type: `table`/`lineChart` tile.
5. Entity navigation markdown: `[Name](/ui/intent/dynatrace.infraops/view_smartscape_technology_inventory#{"extensionNodeType":"{NODE_TYPE}"})`.

## Layout and tile choice

Sizes below assume `columnsCount: 24` declared in `settings`. A readable overview, top to bottom:

| Row | Content | Size (`w` x `h`) |
|---|---|---|
| Header | `markdown` title and config link (22 wide) beside a `markdown` logo (2 wide), same row | 24 x 3 |
| Section titles | one-line `markdown` (`### Currently monitoring`) before each group | 24 x 1 |
| KPIs | 3-4 `singleValue` tiles: node count, current state, key rate | 6 x 3 or 8 x 3 each |
| Trends | 2 `lineChart` / `barChart` tiles side by side | 12 x 6 each |
| Breakdown | `table` with linked names, optional sparklines | 24 x 6 |

Pick the visualization per [visual-design](visual-design.md#choosing-a-chart). Field types each needs (a mismatch renders blank):

| `visualization` | Needs |
|---|---|
| `lineChart`, `areaChart`, `barChart` (over time) | `timeseries` output: time, `interval`, numeric-array values; keep `interval` and `timeframe` if `| fields` follows `timeseries` |
| `categoricalBarChart`, `pieChart`, `donutChart` | scalar value plus a category: `summarize ..., by:{cat}`, or collapse series with `arrayAvg` / `arrayLast` |
| `singleValue` | one value; optional numeric array as sparkline |
| `meterBar`, `gauge` | numeric value; set `valueBoundaries` min and max |
| `honeycomb` | numeric value plus a name per cell |
| `table`, `raw` | any |

`barChart` is a time chart: for values per category use `categoricalBarChart`. Heatmap axes reject `timestamp`; wrap with `toString()`.

## Colour and thresholds

Threshold colouring with the status tokens (`visualizationSettings.thresholds`, works on charts, `singleValue` and `table`):

```json
"thresholds": [ { "id": 1, "field": "", "title": "", "isEnabled": true, "rules": [
  { "id": 0, "color": { "Default": "var(--dt-colors-charts-status-ideal-default, #00bb7b)" },    "comparator": "≥", "label": "OK",       "value": 0 },
  { "id": 1, "color": { "Default": "var(--dt-colors-charts-status-warning-default, #d7b43b)" },  "comparator": "≥", "label": "WARN",     "value": 100 },
  { "id": 2, "color": { "Default": "var(--dt-colors-charts-status-critical-default, #d40036)" }, "comparator": "≥", "label": "CRITICAL", "value": 500 } ] } ]
```

- `field` empty applies the rule to every numeric field; name a field to scope it. Rule values are in the field's base unit (set by `unitsOverrides`), so a response time in microseconds needs microsecond limits.
- Charts: the palette is `visualizationSettings.chartSettings.colorPalette` (tested: `"log-status"` colours `error`/`warn`/`info`/`none` red/yellow/blue/grey; shipped dashboards use `security-risk-level`). The screen palettes `status` and `threshold` do not apply on dashboards (`status` rendered in the default colours). Colour status per series or category instead (all tested on a tenant, colours and legend matched): timeseries and bar charts of a state series use `chartSettings.seriesOverrides` (`[{ "seriesId": ["running"], "override": { "color": { "Default": "var(--dt-colors-charts-status-ideal-default, #00bb7b)" } } }]`, `seriesId` is the series name); categorical bar and donut charts use `chartSettings.categoryOverrides` (`{ "ideal": { "color": "var(--dt-colors-charts-status-ideal-default, #00bb7b)", "added": 1764620000000 } }`, keep the `added` timestamp as shipped dashboards do). Thresholds colour by value; these colour by name. `colorModeType.colorPalette`, as given in some published dashboard settings references, had no effect in a tenant test. `singleValue`: `colorThresholdTarget` is `value` (colour the number) or `background`.
- Treat the first rule as the healthy baseline so a value is never uncoloured.

Example tiles (the shape of [Document shape](#document-shape) applies):

```json
"3": { "type": "data", "title": "Queue length",
  "query": "timeseries q=avg(`dummy.demo.queue.length`), by:{`dt.smartscape.dummy_demo_service`}\n| fieldsAdd service=getNodeName(`dt.smartscape.dummy_demo_service`)\n| fieldsAdd current=arrayLast(q)\n| fields service, current, q, interval, timeframe",
  "visualization": "singleValue",
  "visualizationSettings": { "singleValue": { "recordField": "current", "label": "Queue length" },
    "thresholds": [ { "id": 1, "field": "current", "title": "", "isEnabled": true, "rules": [
      { "id": 0, "color": { "Default": "var(--dt-colors-charts-status-ideal-default, #00bb7b)" },    "comparator": "≥", "label": "OK",   "value": 0 },
      { "id": 1, "color": { "Default": "var(--dt-colors-charts-status-critical-default, #d40036)" }, "comparator": "≥", "label": "HIGH", "value": 50 } ] } ] } }
```

## DQL patterns

**Metric key spelling.** Platform queries use the key spelling the topology pipeline matches. Grail drops the classic `.count` suffix, so platform queries use the bare key ([topology-platform](topology-platform.md#metric-key-spelling-in-grail)); verify it on a tenant that holds the data and flag an unverified spelling in the report.

**A missing metric empties the whole query.** A `timeseries` command naming a metric with no data returns zero rows for the entire command, not one column. Metrics that exist only after an event (error counters, validation failures, conflicts) go in `append [ timeseries ... ]` or a separate query, so one absent series does not blank the table or chart. Check the pattern on a tenant that has the data.

- Chart: `timeseries avg(\`my.metric\`), by: {\`dt.smartscape.{node_type}\`} | fieldsAdd name=getNodeName(\`dt.smartscape.{node_type}\`) | fieldsRemove \`dt.smartscape.{node_type}\` | limit 20`.
- Entity-linked table: `getNodeName` + `toSmartscapeId` + `concat("[", name, "](", intent, ")")` (as in the shape above); mark the link column `"value": "markdown"` in `visualizationSettings.table.columnTypeOverrides`. Per-column units via `visualizationSettings.unitsOverrides` (`identifier`, `unitCategory`, `baseUnit`, ...), matching the metric's unit ([metrics](metrics.md)).
- Histogram: chart derived keys only, backtick-quoted with `.count` kept, aggregated with `sum()` (never `avg()`); `_bucket.count` only with bucket ingestion enabled and `by:{le}`. Spellings and units: [metrics](metrics.md).

  ```dql
  timeseries { total=sum(`{key}_sum.count`), obs=sum(`{key}_count`) }, by: {`dt.smartscape.{node_type}`}
  | fieldsAdd avg_observed = total[] / obs[]
  | fieldsRemove total, obs
  ```

  Do not copy shipped `dqlQuery` blocks that strip the `.count`; they query a nonexistent key.

## Checks

```bash
uv run <skill-dir>/scripts/check.py parse 'extension/documents/*.dashboard.json'
# prints the node types and id fields the pipelines declare, and fails on any node type or
# dt.smartscape.* field a dashboard references that no pipeline declares
uv run <skill-dir>/scripts/check.py dashboard-nodes extension
```

- Classic `dt.entity.*`, `entityName(` and `entityAttr(` are allowed; prefer the smartscape field where the node has one (`dashboard-nodes` does not flag them). Metrics the pipeline does not attach to your node but that carry a Kubernetes dimension use the built-in `dt.smartscape.k8s_cluster` / `dt.smartscape.k8s_node` fields (`dashboard-nodes` accepts `dt.smartscape.k8s_*`); confirm the field on the metric on a tenant, or name it in the report as unverified.
- Every referenced type is string-equal to a declared `nodeType`; every referenced `dt.smartscape.*` equals a declared `nodeIdFieldName` or a declared `nodeType` lowercased (`dashboard-nodes` checks both).
- Every tile ID has a `layouts` entry; filenames end in `.dashboard.json`; `documents.dashboards:` equals the files present, each with `displayName`.
- No bare histogram base key in any query.
- With a tenant available, run each `data` query (see dt-dql-essentials); 0 rows and no error means a wrong node type or a `dt.entity.*` vs `dt.smartscape.*` mix-up. Probe: `smartscapeNodes {NODE_TYPE} | limit 1 | fields id`. Without a tenant, say DQL validation was not run.
