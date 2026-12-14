# Screens: platform (`*.screen.json`)


When run as a subagent, follow the phase 6 rules in [SKILL.md](../SKILL.md): edit only the blocks and files this reference's step owns, and where a question is unresolved apply the stated default and report it as an assumption.

Builds Unified Analysis screens for OpenPipeline (smartscape) node types as JSON files in `extension/screens/`, registered in `extension.yaml`. Prerequisites: the plan's `### Metrics by Feature Set` and `### Deployment Target`, the node types and `extension/openpipeline/` files from [topology-platform](topology-platform.md), and the schema bundle (see SKILL.md, Schemas). Classic screens, plan parsing and routing: [screens-classic](screens-classic.md). For an extension that already has screens: [convert-classic](screens-platform/convert-classic.md), [fix-queries](screens-platform/fix-queries.md), [design](screens-platform/design.md) (what good looks like), [patterns](screens-platform/patterns.md), [visual-design](visual-design.md) and [review-existing](screens-platform/review-existing.md).


## Files

| File | `type` | Purpose |
|---|---|---|
| `category-inventory.screen.json` | `InvExTypeDefinition` | always required: registers the nav category |
| `extension-inventory.screen.json` | `InvExTypeDefinition` | always required: nests the extension under the category |
| `{nodetype}-inventory.screen.json` | `InvExTypeDefinition` | list/explorer view, one per node type |
| `{nodetype}-entitydetails.screen.json` | `EntityDetailsDefinition` | detail page, one per node type |
| `{nodetype}-entitydetailsinjection.screen.json` | `EntityDetailsInjection` | optional: tab into another node's detail page |
| `{nodetype}-invexinjection.screen.json` | `InvExInjection` | optional: content into another inventory view |

`{nodetype}` is the node type lowercase with hyphens. Do not use classic vocabulary in these files: no `entityType`, `tabs` key, `chartsCards`, `entitiesListCards`, `propertiesCard`, `screenType`, `tiles`, no screen-level `variables`.

## Envelope

```json
{ "type": "...", "version": "...", "conditionContext": {}, "target": {}, "metadata": {}, "content": {} }
```

- `type`, `version`, `target`, `content` are required on every file. `conditionContext` is optional (sits between `type` and `target`). `metadata` exists only on node-type inventories.
- `version` is lowercase and is a fixed constant: read `definitions.Version.const` (not `properties.Version`) from `entityDetailsDefinition.schema.json` (or any of the other three screen-document schemas: `entityDetailsInjection`, `invExDefinition`, `invExInjection`) in the schema bundle, e.g. `"1.3.6"`. Do not glob `*.schema.json`: the extension-bundle schemas carry no `Version` const. A mismatch fails validation.
- Node types (`target.nodeType`, `metadata.nodeType`) are UPPER_SNAKE_CASE, copied verbatim from the topology step and string-equal to a `nodeType` in `extension/openpipeline/*.pipeline.json`. No classic `tech:type` colon format, no invented prefix.
- Every layout element `id` (tab, layout, chart-group, dql-table, metadata, message, each chart) is unique within the file and prefixed with the extension or node type, so injections from different extensions cannot collide. Column and filter ids are separate namespaces and may mirror each other.

## Registration screens

```json
{ "version": "{version}", "type": "InvExTypeDefinition",
  "target": { "app": "dynatrace.infraops" },
  "content": { "id": "{category-id}", "displayName": "{Category Name}",
    "content": { "type": "vertical-layout", "items": [] } } }
```

- `category-inventory`: `target.app` is `dynatrace.infraops`, no `invExType`. `content.id` is a short category id (`application`, `infrastructure`); reuse an existing category if one fits.
- `extension-inventory`: same shape plus `target.invExType` = the category id; `content.id` = the extension's full `name:` copied from `extension.yaml` (never reconstructed; not always `com.dynatrace.extension.*`).
- These are the only inventories with `app: dynatrace.infraops` and the only ones without `metadata.nodeType`.

## Inventory screen (`InvExTypeDefinition`, node type)

| Field | Value |
|---|---|
| `target.app` | `"*"` |
| `target.invExType` | extension `name:` from `extension.yaml` (identity), not the node type |
| `target.invExId` | optional, when an app hosts several InvEx instances |
| `metadata.nodeType` | required; the node type listed. Without it the screen binds to nothing. `metadata` accepts no other key |

`content` requires `id` (convention `{NODE_TYPE}-inventory`), `displayName` (plural human label), `content` (must be a `vertical-layout`); accepts `icon` (an `ObsTechBasedIcon` name) and `filtering`. A bare id/field/displayName table is not the target shape: include alerts column, sparkline columns, perspectives, toolbar and filter bar.

```json
{
  "version": "{version}", "type": "InvExTypeDefinition",
  "target": { "app": "*", "invExType": "{extension-name}" },
  "metadata": { "nodeType": "MY_NODE_TYPE" },
  "content": {
    "id": "MY_NODE_TYPE-inventory", "displayName": "{Plural label}",
    "content": { "type": "vertical-layout", "items": [
      { "type": "chart-group", "id": "MY_NODE_TYPE-default-chart", "charts": [
        { "id": "inventory-chart-0", "displayName": "Status",
          "dqlQuery": "timeseries {running=min(`my.node.status`, filter:{matchesValue(status,\"running\")}), stopped=min(`my.node.status`, filter:{matchesValue(status,\"stopped\")})}, by:{`dt.smartscape.my_node`}\n| fieldsAdd metricName=getNodeName(`dt.smartscape.my_node`)\n| fieldsRemove `dt.smartscape.my_node`",
          "visualization": { "type": "TIMESERIES_CHART", "variant": "bar",
            "metrics": { "running": { "color": "#3f962a" }, "stopped": { "color": "#dc172a" } } } } ] },
      { "type": "dql-table", "id": "MY_NODE_TYPE-default-table", "cardTitle": "{Plural label}",
        "displaySearch": true, "interactiveRows": "id", "tableMode": "normal",
        "toolbarItems": [
          { "builtInAction": "COLUMN_VISIBILITY" }, { "builtInAction": "RESET_ORDER" },
          { "builtInAction": "LINE_WRAP" }, { "builtInAction": "EDIT_IN_NOTEBOOK" },
          { "builtInAction": "PIN_TO_DASHBOARD" }, { "builtInAction": "OPEN_WITH" },
          { "builtInAction": "DOWNLOAD_PAGE" }, { "builtInAction": "DOWNLOAD_SELECTED" },
          { "builtInAction": "DOWNLOAD_ALL" },
          { "displayName": "Configure extension", "appId": "dynatrace.extensions.manager",
            "intentId": "go-to-extensions-manager",
            "intentPayload": { "extensions": ["{extension-name}"], "operation": "configure", "appId": "dynatrace.infraops" } } ],
        "dqlQuery": {
          "idField": "id",
          "query": "smartscapeNodes MY_NODE_TYPE\n| fieldsAdd status, `dt.security_context`",
          "lookups": [
            { "builtInLookup": "ALERTS_LOOKUP",
              "filterExpression": "iAny(smartscape.affected_entities[][type] == \"MY_NODE_TYPE\")",
              "lookupField": "smartscape.affected_entities" },
            { "query": "timeseries s=avg(`my.node.status`, scalar:true), status_trend=avg(`my.node.status`, scalar:false), by:{`dt.smartscape.my_node`} | fieldsAdd status_trend=record(timeseries=status_trend, value=s)",
              "sourceField": "id", "lookupField": "`dt.smartscape.my_node`", "fields": ["status_trend"] } ],
          "additionalCommands": [] },
        "columns": [
          { "id": "name", "field": "name", "displayName": "Name", "defaultColumn": true, "sortable": true, "sortDescFirst": true, "perspectives": ["health", "metadata"] },
          { "builtInColumn": "CUSTOM_ALERTS_COLUMN",
            "overrides": { "displayName": "Health alerts", "widthType": "pixels", "widthValue": 200, "defaultColumn": false, "perspectives": ["health"] } },
          { "id": "status_trend", "field": "status_trend", "displayName": "Status", "widthType": "pixels", "widthValue": 200,
            "sortable": false, "defaultColumn": false, "perspectives": ["health"],
            "cellRenderer": { "type": "microChartV2", "variant": "line" } },
          { "id": "status", "field": "status", "displayName": "Current Status", "defaultColumn": false, "sortable": true, "perspectives": ["metadata"] } ],
        "perspectives": [
          { "name": "health", "displayName": "Health", "description": "Health indicators and alerts" },
          { "name": "metadata", "displayName": "Metadata", "description": "All node attributes" } ],
        "alertGroups": [] } ] },
    "filtering": { "id": "MY_NODE_TYPE-filtering", "type": "filtering",
      "filters": [
        { "id": "name", "title": "Name", "type": "text", "fieldIds": "name", "defaultFilter": true },
        { "id": "status", "title": "Status", "type": "text", "fieldIds": "status" } ] }
  }
}
```

### `content.filtering`

Sibling of `content.content` (never inside the layout) and must omit `items` (`additionalProperties: false`). Required: `id`, `type: "filtering"`, `filters`; one filter per filterable column. Filter shapes: text `{id,title,type:"text",fieldIds,defaultFilter}`; numeric `type:"number"` (optional `units` + `baseUnit`); built-in `{"builtInFilter": "ALERT_STATUS_FILTER" | "ALERT_STATUS_WITH_WARNINGS_FILTER"}`. `fieldIds` is a string or string array of fields the table query selects. `defaultFilter: true` (name filter) offers typed free text as that filter's value.

### `dql-table`

Required: `type`, `id`, `dqlQuery`, `columns`. The card heading is `cardTitle` (subtitle `cardDescription`); a bare `title`/`description` on the card fails validation (`additionalProperties: false`; `title` is valid only inside a column, filter or chart section). Others: `displaySearch` (bool, default false), `interactiveRows` (`"id"`: highlights the active row and drives click-through), `tableMode` (`normal` | `compact`), `toolbarItems`, `perspectives`, `alertGroups`.

`dqlQuery` is an object, not a string: required `idField`, `query`; optional `lookups`, `additionalCommands`.

- Node queries use `smartscapeNodes {NODE_TYPE}`, never `fetch dt.entity.*` (classic entities; returns nothing here). It returns `id` and `name`: use bare `name`, not `entity.name`. Add attributes with `fieldsAdd`; run `fieldsFlatten references` before reading `references.*`. Metric queries (`timeseries`, `fetch events`) are unaffected. General DQL: see the dt-dql-essentials skill.
- Every column and filter field must come from the base query or a lookup's `fields`.
- `additionalCommands`: entries need `query`, `fields`, `dependencies`; emit `[]` when unused.

**Lookups**

- `ALERTS_LOOKUP` (built-in): required whenever a `CUSTOM_ALERTS_COLUMN` / `HEALTH_ALERTS_COLUMN` is present. Current form: `filterExpression` `iAny(smartscape.affected_entities[][type] == "{NODE_TYPE}")` and `lookupField` `smartscape.affected_entities`; where the schema allows, `{ "builtInLookup": "ALERTS_LOOKUP" }` alone is enough (both fields default to those values). Never emit `expandField`/`expandFields` or the older `smartscape.affected_entity.ids`/`.types`.
- Query lookups: `query`, `sourceField`, `lookupField`, `fields` are all required.
  - Sparkline: return `record(timeseries=..., value=...)` (as in the example); `sourceField` is `"id"`, `lookupField` the metric's smartscape dimension.
  - Plain numeric column: collapse to the last value with ``| fields `dim`, cpu=arrayLast(arrayRemoveNulls(cpu))``. For count-type series `scalar:true` is the total over the timeframe, not the latest value.
  - Related-node name join: `{"query": "smartscapeNodes MY_HOST | fieldsAdd host_name=name, id", "sourceField": "host_id", "lookupField": "id", "fields": ["host_name"]}`.
- Backtick-quote dotted or colon-bearing names in `sourceField` / `lookupField`.

**Columns**

| Field | Notes |
|---|---|
| `id`, `field`, `displayName` | `id` unique in the table; `field` selected by the query or a lookup |
| `defaultColumn` | `true` only if `perspectives` covers every defined perspective (normally just `name`); else `false` |
| `sortable`, `sortDescFirst` | `sortable: false` on sparkline columns |
| `perspectives` | each value must exist in the table's `perspectives[].name` |
| `widthType` / `widthValue` | `pixels` \| `auto` \| `ratio`; number |
| `type` | `text` (default), `number`, `date`, `array`, `record`, `bit`, `sparkline`, `meterbar`, `gantt`, `log-content`, `markdown`; non-text right-aligns |
| `cellRenderer` | see below |

- Column order: `name` first, then metric columns. `builtInColumn` values: `HEALTH_ALERTS_COLUMN`, `CUSTOM_ALERTS_COLUMN` only; the example below shows `CUSTOM_ALERTS_COLUMN`.
- `overrides` on a built-in column accepts only `displayName`, `perspectives`, `defaultColumn`, `widthType`, `widthValue` (`sortable`/`type` fail validation).
- `cellRenderer`: `{type: microChartV2, variant: line|area}` (pairs with a `record(...)` lookup; also `color`, `min`, `max`, `valueFormatter`); `{type: byte|percent|count}`; `{type: duration, useSeconds: true}`; `{type: percentBar}`; `{type: meterBar, label}`; `unitRenderer` (see below).

**Perspectives**: entries take `name` (required), `displayName`, `description`, `defaultSorting`. Convention is exactly two: `health` (name, alerts, trend/status columns) and `metadata` (name plus every attribute).

**`toolbarItems`**: `builtInAction` enum is exactly `COLUMN_VISIBILITY`, `RESET_ORDER`, `LINE_WRAP`, `EDIT_IN_NOTEBOOK`, `PIN_TO_DASHBOARD`, `OPEN_WITH`, `DOWNLOAD_PAGE`, `DOWNLOAD_SELECTED`, `DOWNLOAD_ALL`; emit all nine in that order, then the Configure-extension intent action (`displayName` required, plus `appId`, `intentId`, `intentPayload`). `intentPayload.extensions` holds the extension `name:` as a bare string inside the array, no extra quotes. The schema types `intentPayload` as `Record<string,string>`, so the shipped array-valued `extensions` is flagged by validators; follow the shipped form. Emit `toolbarItems`, not `actions`: `actions` is intent-only and rejects `builtInAction` entries.

**`alertGroups`**: always `[]` on every inventory table: an empty array makes every alert related to the entity show. Do not list alert types.

### Inventory charts

Inventory charts are optional; a status or health chart over all nodes is a useful default. A `chart-group` needs only `type`, `id`, `charts` (`cardTitle`, `mode`, `defaultVisibleChartsNumber` normally omitted). Inventory charts summarise all nodes, so they must not use `toSmartscapeId($(entityId))`: group by the smartscape dimension, label with `getNodeName()`, then `fieldsRemove` the dimension (see example). `visualization.metrics.{alias}` colours series by DQL alias (`#3f962a` healthy, `#dc172a` failed); entries also take `seriesType` (`line`/`area`/`bar`) and `seriesOverrides`.

## Detail screen (`EntityDetailsDefinition`)

Layout guidance (defaults, not requirements; where the user or the organisation has a standard, follow that):

- Start with an Overview tab showing health and current state, then a Properties tab holding the `metadata` element, then tabs named for the question they answer, and the `events` element on the last tab.
- Keep tab titles short and in sentence case; leave the technology name out.
- A tab with only a few charts reads better merged into a related tab. A tab that must stay gated stays separate (below).
- Choose the chart by metric: bar for availability and zero-is-healthy events, line or area for trends, a single value for current state, pie only for a proportion at one point in time.
- Related node types fit one tab with a section per type when there are a few, or one tab each when there are many.

The example below has no Events tab and no merge, so it is a shape reference only.

| Field | Value |
|---|---|
| `target.app` | `"*"` |
| `target.nodeType` | the node type, equal to the inventory's `metadata.nodeType` |
| `target.invExId` | optional |
| `metadata` | not allowed on a detail screen |

`content` is `{type: "details", id, content: {type: "tabs", items: [...]}}`; `header` is optional and normally omitted (page uses the node name); `alertGroups` / `alertQueryParams` optional.

### Tabs and gating

- A `tab` requires `type`, `id`, `title`, `content` (an array). Wrap the children in exactly one `vertical-layout`; a `tab`'s children key is `content`, a `vertical-layout`/`horizontal-layout`'s is `items` (both `additionalProperties: false`).
- Every tab carries an explicit `conditions` array (`[]` when ungated).
- Gate each metric-driven tab via top-level `conditionContext`, one probe query per gated metric; naming convention `metricAvailable.{metric.key}`:

```json
"conditionContext": {
  "query": ["timeseries metric=count(my.node.status, scalar: true), nonempty: true, from:now()-5d | fields metricAvailable.my.node.status=isNotNull(metric)"],
  "resultFields": ["metricAvailable.my.node.status"]
}
```
```json
"conditions": [ { "type": "dql-variable", "variable": "metricAvailable.my.node.status", "value": true } ]
```

- Every `conditions[].variable` must be in `resultFields`, and every `resultFields` entry produced by a query. Other condition: `{ "type": "extensionConfigured", "featureSets": [...], "aboveOrEqualVersion": "...", "activatedOnHost": true }` (gates on configuration, not data).
- A `message` card supplements a gate, never replaces it: a disabled feature set must hide its tab, not show blank charts. Keep `conditionContext` queries fast.
- Do not merge a gated tab into an ungated one: the gate is lost.

### Charts

- Scope every detail-page chart to the current entity inside `timeseries`: `filter:{`dt.smartscape.my_node` == toSmartscapeId($(entityId))}`. `$(entityId)` is the only entity-context expression and is never quoted; without it the chart shows all entities.
- `chart-group` requires `type`, `id`, `charts`. On detail pages also set `cardTitle`, `mode: "NORMAL"`, `searchEnabled: true`. `mode: "COMPACT"` renders only `SINGLE_VALUE` charts (other types are dropped) at reduced height with no header, axes or legend, which also removes the doubled title a `SINGLE_VALUE` shows in a `NORMAL` group: put KPI single values in their own `COMPACT` group and everything else in a `NORMAL` group. `sections` are optional (`[{ "id", "title" }]`; `title`, not `displayName`); when a group has them, every chart carries a `sectionId` naming one of them. A section shows at most 6 charts by default: set `defaultVisibleChartsNumber` (6 or fewer) only on groups holding more than 6 charts.
- `visualization.type`: `TIMESERIES_CHART` (variant `line` | `bar` | `area`), `SINGLE_VALUE`, `CATEGORICAL_CHART`, `PIE_CHART`, `DONUT_CHART`, `METER_BAR_CHART`, `MULTI_METER_BAR_CHART`. A `SINGLE_VALUE` needs the series collapsed first: `| fieldsAdd alias=array(arrayLast(alias))`.
- State/status charts add `| fieldsAdd metricName` for the legend. No duplicate field aliases in a query. In `record()` use `dt.smartscape.*` dimensions, never `dt.entity.*`; no `dt.entity.` string anywhere in a screen file.

### Layout elements

| `type` | Component |
|---|---|
| `vertical-layout`, `horizontal-layout` | Stack children vertically or horizontally (`items`) |
| `chart-group` | One or more charts |
| `dql-table` | DQL-driven table |
| `metadata` | Key-value property list, the Properties tab ([below](#metadata-element-properties-tab)) |
| `logs` | Log viewer |
| `events` | Events list: `{ "type": "events", "id": "..." }`, optional `conditions`; the schema has no other key |
| `alerts-table` | Alerts table |
| `message` | Static banner ([below](#message)) |
| `filtering` | Filter bar; on an inventory it sits at `content.filtering` ([above](#contentfiltering)) |

### Minimal detail example

```json
{
  "version": "{version}", "type": "EntityDetailsDefinition",
  "target": { "app": "*", "nodeType": "MY_NODE_TYPE" },
  "conditionContext": {
    "query": ["timeseries metric=count(my.node.status, scalar: true), nonempty: true, from:now()-5d | fields metricAvailable.my.node.status=isNotNull(metric)"],
    "resultFields": ["metricAvailable.my.node.status"] },
  "content": { "type": "details", "id": "my_node-details", "content": { "type": "tabs", "items": [
    { "type": "tab", "id": "my_node_overview", "title": "Overview",
      "conditions": [ { "type": "dql-variable", "variable": "metricAvailable.my.node.status", "value": true } ],
      "content": [ { "type": "vertical-layout", "items": [
        { "type": "chart-group", "id": "my_node_overview_charts", "cardTitle": "Node overview", "mode": "NORMAL",
          "searchEnabled": true,
          "charts": [ { "id": "my_node_overview_charts-chart-0", "displayName": "Status",
            "dqlQuery": "timeseries {running=min(`my.node.status`, filter:{matchesValue(status,\"running\")})}, by:{`dt.smartscape.my_node`}, filter:{`dt.smartscape.my_node` == toSmartscapeId($(entityId))}",
            "visualization": { "type": "TIMESERIES_CHART", "variant": "bar", "metrics": { "running": { "color": "#3f962a" } } } } ] } ] } ] },
    { "type": "tab", "id": "my_node-properties", "title": "Properties", "conditions": [],
      "content": [ { "type": "vertical-layout", "items": [
        { "type": "metadata", "id": "my_node-properties-metadata",
          "dqlQuery": "smartscapeNodes MY_NODE_TYPE | filter id == toSmartscapeId($(entityId)) | fieldsFlatten references | fieldsRemove id, lifetime, type, references" } ] } ] },
    { "type": "tab", "id": "my_node-children", "title": "Children", "conditions": [],
      "content": [ { "type": "vertical-layout", "items": [
        { "type": "dql-table", "id": "my_node-children-table", "cardTitle": "Child nodes",
          "dqlQuery": {
            "idField": "child.record",
            "query": "smartscapeNodes MY_CHILD_TYPE\n| filter references[`runs_on.my_node`][0] == toSmartscapeId($(entityId))\n| fieldsAdd `my:child.id` = id, child.record = record(entityId=id, displayName=name, dimension=\"dt.smartscape.my_child\")",
            "lookups": [ { "query": "timeseries uptime=avg(my.child.uptime, scalar:true), by:{`dt.smartscape.my_child`}",
              "sourceField": "`my:child.id`", "lookupField": "`dt.smartscape.my_child`", "fields": ["uptime"] } ] },
          "columns": [
            { "id": "child.record", "field": "child.record", "displayName": "Name", "type": "text", "widthType": "auto", "sortable": true, "sortDescFirst": true, "defaultColumn": false },
            { "id": "uptime", "field": "uptime", "displayName": "Uptime", "type": "number", "widthType": "auto", "sortable": true, "defaultColumn": false,
              "cellRenderer": { "type": "unitRenderer", "abbreviate": true, "maximumFractionDigits": "2", "unit": "units.time.second" } } ] } ] } ] }
  ] } }
}
```

### `metadata` element (Properties tab)

Required `type`, `id`; accepts `dqlQuery`, `cardTitle`, `cardDescription`, `conditions`, `overrideMetadataRegistry`. Canonical query: select the node, `fieldsFlatten references`, `fieldsRemove id, lifetime, type, references`. `overrideMetadataRegistry` maps raw fields to `{ "displayName": "..." }` (optionally `type`, `suffix`, `fieldGroups`).

### Related-entity `dql-table`

- Filter by relationship, not node id: ``filter references[`{edge}.{target_node}`][0] == toSmartscapeId($(entityId))`` (bracket form needs no `fieldsFlatten`).
- Linkable name column: `record(entityId=id, displayName=name, dimension="dt.smartscape.{node}")` (the key is `dimension=`; `dim=` is the old pattern), set as `idField`. Keep the raw `id` in a separate aliased field; lookups join on that raw field, not the record.
- One `scalar:true` lookup per metric column.

### `unitRenderer`

Metric columns are `"type": "number"` with `{ "type": "unitRenderer", "abbreviate": true, "maximumFractionDigits": "2", "unit": "units.time.second" }`.

- `maximumFractionDigits` / `minimumFractionDigits` are strings (`"2"`), not numbers. `suffix` is optional; `abbreviate: false` where exact figures matter.
- Common `unit` values: `units.time.second`, `units.time.millisecond`, `units.data.byte`, `units.percentage.percent`, `units.unspecified.count`, `units.unspecified.count_per_second` (full catalogue: `units.*`).
- Do not mix `unitRenderer` with the schema's equivalent `unit` renderer type in one screen.
- Histogram series units: `_count` -> `units.unspecified.count`; `_sum.count` and averages -> the base metric's unit (`_seconds` -> `units.time.second`); `_bucket.count` -> base unit by shipped convention. Unit mapping details: [metrics](metrics.md).

### `message`

`{ "type": "message", "id": "...", "conditions": [], "content": { "type": "MESSAGE", "color": "INFO", "text": "..." } }`. Use instead of invented filler for a sparse tab. In a metadata extension there is no feature set to enable: state that the metric is not being ingested and name the ingest configuration and its owner from the plan's `### Ingest Path`.

## Histogram metrics in DQL

A `histogram` plan row is one row but three series; the base key is never queryable. Derived keys, units, `sum()`-not-`avg()`, `.count` retention and `le` rules: [metrics](metrics.md#histograms). Chart `_bucket.count` only when the plan says bucket ingestion is enabled, always `by:{le}`; no `percentile()` without confirming the Metrics powered by Grail rate card. Backtick-quote derived keys in DQL.


```dql-template
timeseries observations=sum(`<key>_count`), by:{`dt.smartscape.my_node`},
  filter:{`dt.smartscape.my_node` == toSmartscapeId($(entityId))}
```

Average (division is inline in DQL on platform; `[]` is element-wise array division). Aggregate both sides inside `timeseries` before dividing; no `default:0` on the denominator (it turns "no data" into a division by zero):

```dql-template
timeseries { total=sum(`<key>_sum.count`), obs=sum(`<key>_count`) },
  by:{`dt.smartscape.my_node`},
  filter:{`dt.smartscape.my_node` == toSmartscapeId($(entityId))}
| fieldsAdd avg_observed = total[] / obs[]
| fieldsRemove total, obs
```

Scalar lookup for a table column (`"fields": ["avg_observed"]`):

```dql
timeseries { total=sum(`<key>_sum.count`, scalar:true), obs=sum(`<key>_count`, scalar:true) },
  by:{`dt.smartscape.my_node`}
| fieldsAdd avg_observed = if(obs > 0, total / obs, else: null)
| fields `dt.smartscape.my_node`, avg_observed
```

Availability gate: probe `<key>_count` (the base key hides the tab permanently; `_bucket.count` hides it on default deployments), variable named for the base key: ``count(`<key>_count`, scalar: true) ... fields metricAvailable.<key>=isNotNull(metric)``.

### Histogram probes

Run against a tenant when the plan has a histogram row (semantics are tenant-dependent):

- Delta or running total? Chart ``sum(`<key>_count`)`` over 2h: rising staircase = cumulative, noisy band = deltas. If `_count` is cumulative while `_sum.count` is a delta, the sum / count average is invalid: stop and tell the user.
- Cumulative buckets (only if a bucket chart is in scope)? If ``sum(`<key>_bucket.count`, filter:{le=="+Inf"})`` equals ``sum(`<key>_count`)``, buckets are cumulative: never stack them (no `bar`/`area`, pie, donut); use `TIMESERIES_CHART` variant `line` by `le`, or `CATEGORICAL_CHART` for a snapshot.
- Percentiles resolve? Only if requested; on failure drop the chart.

## Injection screens

Use when the plan relates this technology to a built-in or foreign node type (`HOST`, `PROCESS`). Always gate with a `conditionContext` plus `dql-variable` condition: an ungated injection appears on every host/process on the tenant.

| | `EntityDetailsInjection` | `InvExInjection` |
|---|---|---|
| Injects into | entity detail page | inventory list view |
| `target` keys | `app`, `nodeType` | `app`, `invExType` (+ optional `invExId`) |
| `content` | a `tab` | any layout element (`vertical-layout`, `chart-group`, `dql-table`) |
| Gate on | the tab's `conditions` | the injected element's `conditions` |
| Chart scoping | `toSmartscapeId($(entityId))` | none (list view; group by dimension, `getNodeName()`) |

`target.app`: `"*"` for all apps rendering the type, or a specific app id. Scoping follows the page the content lands on, not the file name.

```json
{
  "type": "EntityDetailsInjection", "version": "{version}",
  "conditionContext": {
    "query": ["timeseries metric=count(my.ext.metric, scalar: true), nonempty: true, from:now()-5d, by:{`dt.smartscape.my_node`}, filter:{`dt.smartscape.my_node` == toSmartscapeId($(entityId))} | fields metricAvailable.my.ext.metric=isNotNull(metric)"],
    "resultFields": ["metricAvailable.my.ext.metric"] },
  "target": { "app": "*", "nodeType": "PROCESS" },
  "content": { "type": "tab", "id": "{unique-id}", "title": "{Tab label}",
    "conditions": [ { "type": "dql-variable", "variable": "metricAvailable.my.ext.metric", "value": true } ],
    "content": [ { "type": "vertical-layout", "items": [
      { "type": "chart-group", "id": "{unique-id}", "cardTitle": "{Card title}", "mode": "NORMAL", "searchEnabled": true,
        "charts": [ { "id": "{unique-id}", "displayName": "{Chart label}",
          "dqlQuery": "timeseries {v=avg(my.ext.metric)}, by:{dim, `dt.smartscape.my_node`}, filter:{`dt.smartscape.my_node` == toSmartscapeId($(entityId))} | fieldsAdd metricName=dim",
          "visualization": { "type": "TIMESERIES_CHART", "variant": "bar" } } ] } ] } ] }
}
```

## Registration in extension.yaml

`extension/screens/` is not auto-discovered: a file without an entry ships and silently does nothing. Paths are relative to `extension/`. Order: the two registration screens, then inventory + details per node type, then injections.

```yaml
documents:
  screens:
    - path: screens/category-inventory.screen.json
    - path: screens/extension-inventory.screen.json
    - path: screens/{nodetype}-inventory.screen.json
    - path: screens/{nodetype}-entitydetails.screen.json
```

## Rules and verification

**Metric key spelling.** Platform queries use the key spelling the topology pipeline matches. Grail drops the classic `.count` suffix, so platform queries use the bare key ([topology-platform](topology-platform.md#metric-key-spelling-in-grail)); verify it on a tenant that holds the data and flag an unverified spelling in the report.

**A missing metric empties the whole query.** A `timeseries` command naming a metric with no data returns zero rows for the entire command, not one column. Metrics that exist only after an event (error counters, validation failures, conflicts) go in `append [ timeseries ... ]` or a separate query, so one absent series does not blank the table or chart. Check the pattern on a tenant that has the data.

- Both registration screens exist; every generated file (injections included) is in `documents.screens`.
- Each file has `type`, lowercase `version` equal to the schema const, `target`, `content`; target keys match the type (inventory and `InvExInjection`: `app` + `invExType`; details and `EntityDetailsInjection`: `app` + `nodeType`).
- Node-type inventory: `metadata.nodeType` present, `target.app` `"*"`, `target.invExType` = extension `name:`. Detail screen: no `metadata`.
- Chart scoping follows the page: `toSmartscapeId($(entityId))` (unquoted) on detail and details-injection charts, never on inventory or invex-injection charts.
- `smartscapeNodes` for nodes; no `fetch dt.entity.*` (a metric dimension genuinely named `dt.entity.<x>` on the series is fine; confirm on data), `entity.name`, `dim=` in record links, `Info` as a tab title, or `$name` placeholders; no `func:` keys (arithmetic is DQL).
- Metric keys are plan keys or derived forms of a histogram row; no bare histogram base key, no dotted `<key>.count`/`<key>.sum`; `_bucket.count` only with `by:{le}`.
- Metric tabs gated; explicit `conditions` and a single `vertical-layout` per tab; every `chart-group` has `searchEnabled`; a chart in a group with `sections` has a `sectionId`; inventory has `alertGroups: []` and no `expandField(s)`/`affected_entity`.
- `CUSTOM_ALERTS_COLUMN` implies `ALERTS_LOOKUP`; `microChartV2` implies a `record(...)` lookup; every `columns[].field` and `filtering.filters[].fieldIds` resolves to a selected or looked-up field; column `perspectives` values exist; `unitRenderer` digits are strings.
- Identifiers (node types, metric keys) match the topology step character for character.

```bash
uv run <skill-dir>/scripts/check.py parse 'extension/screens/*.screen.json'
```

Then validate each file against its schema in the schema bundle (see SKILL.md, Schemas): `invExDefinition`, `entityDetailsDefinition`, `entityDetailsInjection`, `invExInjection`. If a tenant is available, run each screen's DQL (0 rows without error usually means a wrong edge type, a `dt.entity.*` vs `dt.smartscape.*` mismatch, or a histogram base key) and the histogram probes.
