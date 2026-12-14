# Converting classic UA screens to DQL

Convert classic Universal Analysis (UA) screens to Extensions 2.0 `*.screen.json` using pure DQL, and fill gaps where `extension.yaml` defines a card that has no matching tab. Use it on an extension that already has classic `screens:` cards; to build screens from a plan, use [screens-platform](../screens-platform.md), whose schema rules apply to everything generated here.

These patterns are general-purpose — they apply to any extension entity type. Examples use DB2 as a concrete illustration only.

## Contents
- [Auditing extension.yaml cards against screen JSON tabs](#auditing-extensionyaml-cards-against-screen-json-tabs)
- [Generating a missing CHART_GROUP tab](#generating-a-missing-chart_group-tab)
- [Generating a missing LOGS tab](#generating-a-missing-logs-tab)
- [Generating a missing ENTITIES_LIST tab](#generating-a-missing-entities_list-tab)
- [Generating a missing DQL_TABLE tab](#generating-a-missing-dql_table-tab)
- [Converting card conditions to tab conditions](#converting-card-conditions-to-tab-conditions)
- [Converting a classic logs card to a dql-table tab](#converting-a-classic-logs-card-to-a-dql-table-tab)
- [Related-entities tab using traverse](#related-entities-tab-using-traverse)

> Common DQL fixes referenced below (`dt.entity.*` → `dt.smartscape.*`, `toSmartscapeId()` quoting, `FIELD_SPECIFIED_TWICE`, state/status `fieldsAdd metricName`) live in [fix-queries](fix-queries.md), which also has the verification steps to run on every converted query.

---

## Auditing extension.yaml cards against screen JSON tabs

**Context:** The `detailsSettings.layout.cards` array in `extension.yaml` is the authoritative list of what a UA screen shows for a given entity type. Each card entry has a `key` that should map to a tab `id` in the corresponding `*.screen.json` file. Use this workflow to find gaps and generate missing tabs.

### Step 1 — Enumerate cards from extension.yaml

For the target entity type (e.g. `sql:db2_instance`), locate its `detailsSettings.layout.cards` array in `extension.yaml`. List every entry that has a `key` — skip `type: INJECTIONS` entries (they have no key and are framework-injected).

For each card, note:
- `key` — the identifier to match against tab `id` in the screen JSON
- `type` — one of `CHART_GROUP`, `ENTITIES_LIST`, `DQL_TABLE`, `LOGS`
- `conditions` — any `metricAvailable` conditions (used to generate tab `conditions` in the screen JSON)

Then collect the full definitions:
- `CHART_GROUP` → find under `chartsCards` by matching `key`
- `ENTITIES_LIST` → find under `entitiesListCards` by matching `key`
- `DQL_TABLE` → find under `dqlTableCards` by matching `key`
- `LOGS` → find under `logsCards` by matching `key`

**Example (DB2 instance):**
```
Cards in detailsSettings.layout.cards:
  summary          (CHART_GROUP)
  hadr             (CHART_GROUP)    conditions: metricAvailable db2.hadr_connect_status
  members          (ENTITIES_LIST)
  instance_members_table_dql (DQL_TABLE)  conditions: metricAvailable db2.appl_cur_cons
  instance_connections  (CHART_GROUP)    conditions: metricAvailable db2.active_connections
  instance_sql_activity (CHART_GROUP)    conditions: metricAvailable db2.appl_cur_cons
  instance_sql_performance (CHART_GROUP) conditions: metricAvailable db2.appl_cur_cons
  instance_buffer_pools (CHART_GROUP)    conditions: metricAvailable db2.appl_cur_cons
  instance_transaction_log (CHART_GROUP) conditions: metricAvailable db2.total_log_used
  top_current_sql  (LOGS)
```

### Step 2 — Enumerate tabs from the screen JSON

In the screen JSON file, collect the `id` of every object with `"type": "tab"` at the top level of the `tabs` array. The `id` is what gets matched against the card `key`.

### Step 3 — Identify missing tabs

Compare the two lists. A card is **missing** if its `key` does not appear as a tab `id` in the screen JSON. Report the gap as a table:

| Card key | Type | In screen JSON? |
|---|---|---|
| `summary` | CHART_GROUP | ✅ |
| `hadr` | CHART_GROUP | ✅ |
| `top_current_sql` | LOGS | ❌ missing |

### Step 4 — Generate missing tabs

For each missing card, look up its full definition in `extension.yaml` and generate the equivalent DQL-based tab using the per-type rules below.

---

## Generating a missing CHART_GROUP tab

Each chart in `chartsCards[key].charts` has either a `dqlQuery` field (already DQL — adapt it) or only a `metricSelector` (derive DQL from the metric name and the entity's smartscape node type).

**If a `dqlQuery` is present** — convert it to a modern `timeseries` query by:
1. Replacing `dt.entity.*` dimension field names with `dt.smartscape.*` equivalents (see `fix-queries.md` → `dt.entity.*` IDs).
2. Replacing `==$(entityId)` with `== toSmartscapeId($(entityId))` in all filter clauses.
3. Removing inline `TODO` comments.
4. Ensuring unique aliases (see `fix-queries.md` → `FIELD_SPECIFIED_TWICE`).
5. Appending `| fieldsAdd metricName = <dimension>` for state/status metrics (see `fix-queries.md` → state/status charts).

**If only `metricSelector` is present** — derive the DQL:
- Extract the metric key from `metricSelector` (strip `:splitBy(...)`).
- Use `timeseries alias=avg(<metric_key>), filter:{<smartscape_dimension>==toSmartscapeId($(entityId))}` as a starting DQL.
- Run `mcp__dynatrace-mcp__execute-dql` to confirm the metric exists and choose the right aggregation (`sum`, `avg`, `max`).

Tab JSON template for a chart-group. A tab's `content` holds one `vertical-layout`, and a `chart-group` takes `charts`, each with a `displayName` and a string `dqlQuery` ([screens-platform](../screens-platform.md#charts)):
```json
{
  "type": "tab",
  "id": "<card_key>",
  "title": "<chartsCards.displayName>",
  "conditions": [],
  "content": [
    {
      "type": "vertical-layout",
      "items": [
        {
          "type": "chart-group",
          "id": "<card_key>_charts",
          "cardTitle": "<chartsCards.displayName>",
          "mode": "NORMAL",
          "searchEnabled": true,
          "charts": [
            {
              "id": "<card_key>_charts-chart-0",
              "displayName": "<chart.displayName>",
              "dqlQuery": "<converted DQL>",
              "visualization": { "type": "TIMESERIES_CHART", "variant": "bar" }
            }
          ]
        }
      ]
    }
  ]
}
```

Fill `conditions` as described in [Converting card conditions](#converting-card-conditions-to-tab-conditions). A converted card does not have to stay its own tab: tab naming, merging small tabs and chart choice follow [screens-platform](../screens-platform.md) (and [review-existing](review-existing.md) for a screen that is already converted).

---

## Generating a missing LOGS tab

`LOGS` cards map to `dql-table` tabs using `fetch logs`. Follow the full [Converting a classic logs card to a dql-table tab](#converting-a-classic-logs-card-to-a-dql-table-tab) pattern below.

Key inputs from the `logsCards` definition in `extension.yaml`:
- `displayName` → tab `title`
- `description` → `dql-table` `description`
- The `ingest: log` subgroup in the extension's monitoring section → provides the `event.group` value and available log attributes

---

## Generating a missing ENTITIES_LIST tab

`ENTITIES_LIST` cards with an `entitySelectorTemplate` map to `dql-table` tabs using the [Related-entities tab using traverse](#related-entities-tab-using-traverse) pattern below.

Key inputs from the `entitiesListCards` definition:
- `entitySelectorTemplate` — indicates the related entity type and relationship direction
- `charts` — the mini-charts shown per row become `lookups` in the `dqlQuery`
- `displayName` → tab `title`

Extract the related entity type from `entitySelectorTemplate` (e.g. `type(sql:db2_database_member)`) and convert to the node type used in `smartscapeNodes` (e.g. `DB_DATABASE_MEMBER_DB2`). Then follow the traverse pattern to build the entity link column.

---

## Generating a missing DQL_TABLE tab

`DQL_TABLE` cards in `extension.yaml` already contain a `query` field with DQL. Apply the same entity-ID and `dt.entity.*` fixes as for CHART_GROUP (see `fix-queries.md`), then wrap in the standard dql-table tab structure.

---

## Converting card conditions to tab conditions

A classic `metricAvailable` condition becomes a probe query in the screen's top-level `conditionContext` plus a `dql-variable` condition on the tab. The pipe-delimited string form (`metricAvailable|metric=...|entitySelectorTemplate=...`) belongs to classic `screens:` blocks and is not valid in a platform screen.

```yaml
# extension.yaml
conditions:
  - metricAvailable|metric=db2.hadr_connect_status:filter(in("dt.entity.sql:db2_instance", entitySelector("entityId($(entityId))")))|lastWrittenWithinDays=5
```

```json
// screen JSON, top level
"conditionContext": {
  "query": [
    "timeseries metric=count(db2.hadr_connect_status, scalar: true), nonempty: true, from:now()-5d | fields metricAvailable.db2.hadr_connect_status=isNotNull(metric)"
  ],
  "resultFields": ["metricAvailable.db2.hadr_connect_status"]
}

// on the tab
"conditions": [
  { "type": "dql-variable", "variable": "metricAvailable.db2.hadr_connect_status", "value": true }
]
```

Rules:
- Take the metric key from `metric=` (everything before `:filter`). The entity filter is dropped: the probe only asks whether the metric has data.
- `lastWrittenWithinDays=N` becomes `from:now()-Nd` in the probe. With no value, use `5d`.
- One probe query and one result field per unique metric; tabs that share a metric share the field. Every `conditions[].variable` must be in `resultFields` and every result field must be produced by a query ([screens-platform](../screens-platform.md#tabs-and-gating)).
- A card with no conditions gives `"conditions": []`.
- Tabs built only from smartscape queries (Properties, related-entity tables) need no condition: the entity existing proves the data.

---

## Converting a classic logs card to a dql-table tab

**Context:** Classic UA screens include log cards (backed by `ingest: log` subgroups in `extension.yaml`) to display things like top current SQL queries. These convert to a `dql-table` tab using `fetch logs` DQL. Logs link to smartscape entities via `dt.smartscape.<node_type_lowercase>` fields — use these, not the legacy `dt.entity.sql:...` field.

### Step 1 — Discover the log structure

Run this to confirm the smartscape field name and available attributes (replace node type as needed):

```dql
fetch logs
| filter isNotNull(dt.smartscape.db_instance_db2)
| limit 1
```

Check the result for:
- Which `dt.smartscape.*` field links this log to the entity (type `smartscape_id`).
- Which log attributes correspond to the columns you want to display.
- The `event.group` value used to identify this log type (e.g. `top_current_queries`).

### Step 2 — Build the entity filter

The `dt.smartscape.<node_type>` field is type `smartscape_id`, **not** a plain string. Use `toSmartscapeId($(entityId))` — raw string comparison returns 0 results with a warning:

```dql-snippet
// Wrong — dt.entity.sql:... is the legacy field; also cannot compare smartscape_id to a raw string
| filter `dt.entity.sql:db2_instance` == "$(entityId)"

// Correct — use the smartscape field with toSmartscapeId()
| filter `dt.smartscape.db_instance_db2` == toSmartscapeId($(entityId))
```

### Step 3 — Full query pattern

```dql-template
fetch logs
| filter event.group == "top_current_queries"
| filter `dt.smartscape.db_instance_db2` == toSmartscapeId($(entityId))
| sort toLong(elapsed_time_seconds) desc
| limit 50
| fields timestamp, content, elapsed_time_seconds, application_name, session_auth_id, activity_state, activity_type, total_cpu_time_microseconds, rows_read, rows_returned, query_cost_estimate_timerons, coordinating_member
```

**Rules:**
- Always filter by `event.group` first to scope to the specific log type, then by entity.
- Numeric log attributes are stored as strings — use `toLong()` or `toDouble()` inside `sort` for correct numeric ordering (e.g. `sort toLong(elapsed_time_seconds) desc`).
- `$(entityId)` is unquoted inside `toSmartscapeId()` — same rule as all other smartscape filters.

### Step 4 — Tab JSON structure

Log tables use `dql-table`. The schema requires `idField` in every `dqlQuery`, so name a selected field that is as unique per row as the data allows (below, `timestamp`). Leave `interactiveRows` unset: there is no entity to click through to.

```json
{
  "type": "tab",
  "id": "instance_top_current_queries",
  "title": "Top Current Queries",
  "conditions": [],
  "content": [
    {
      "type": "vertical-layout",
      "items": [
        {
          "type": "dql-table",
          "id": "instance_top_current_queries",
          "cardTitle": "Top Current Queries",
          "cardDescription": "The top 50 currently executing queries reported once every 5 minutes. Queries reported are those executing at that point in time and is based on the elapsed time.",
          "dqlQuery": {
            "idField": "timestamp",
            "query": "fetch logs\n| filter event.group == \"top_current_queries\"\n| filter `dt.smartscape.db_instance_db2` == toSmartscapeId($(entityId))\n| sort toLong(elapsed_time_seconds) desc\n| limit 50\n| fields timestamp, content, elapsed_time_seconds, application_name, session_auth_id, activity_state, activity_type, total_cpu_time_microseconds, rows_read, rows_returned, query_cost_estimate_timerons, coordinating_member"
          },
          "columns": [
            {
              "id": "timestamp",
              "field": "timestamp",
              "displayName": "Timestamp",
              "type": "text",
              "widthType": "auto",
              "sortable": true
            },
            {
              "id": "content",
              "field": "content",
              "displayName": "SQL Statement",
              "type": "text",
              "widthType": "auto",
              "sortable": false
            },
            {
              "id": "elapsed_time_seconds",
              "field": "elapsed_time_seconds",
              "displayName": "Elapsed Time (s)",
              "type": "number",
              "widthType": "auto",
              "sortable": true
            }
          ]
        }
      ]
    }
  ]
}
```

**Column type rules for log attributes:**
- Declare `"type": "number"` for numeric log attributes even though they are stored as strings — the renderer handles the cast.
- Set `"sortable": false` for long-text fields like SQL statement content.

The `event.group` value, the `dt.smartscape.*` filter field, and available columns all vary per extension — run the Step 1 discovery query to find them for the extension you are converting.

---

## Related-entities tab using traverse

**Context:** Entity detail screens should include a `dql-table` tab that links to related entities (parent or children), making them clickable/navigable. Use `traverse` for forward/backward traversal of the smartscape graph. This is what an `ENTITIES_LIST` card converts into.

```json
{
  "type": "tab",
  "id": "member-list-instances_dql",
  "title": "Instance",
  "conditions": [],
  "content": [
    {
      "type": "vertical-layout",
      "items": [
        {
          "type": "dql-table",
          "id": "member-list-instances_dql",
          "cardTitle": "Instance",
          "dqlQuery": {
            "idField": "instance",
            "query": "smartscapeNodes DB_DATABASE_MEMBER_DB2\n| filter id == toSmartscapeId($(entityId))\n| traverse {\"runs_on\"}, {\"DB_INSTANCE_DB2\"}, direction:\"forward\"\n| fieldsAdd id, instance = record(entityId=id, displayName=name, dimension=\"dt.smartscape.db_instance_db2\")"
          },
          "columns": [
            {
              "id": "instance_record",
              "field": "instance",
              "displayName": "Instance",
              "type": "text",
              "widthType": "auto",
              "sortable": true
            }
          ]
        }
      ]
    }
  ]
}
```

**Rules:**
- Wrap `traverse` edge type and node type in `{}`: `traverse {"runs_on"}, {"DB_INSTANCE_DB2"}` — omitting the braces produces an INFO warning.
- Use `direction:"forward"` when the current entity has a `references[edge.target]` field pointing to the related entity (e.g. member → instance, tablespace → member).
- Use `direction:"backward"` when the related entities point TO the current entity (e.g. instance ← member, cluster ← instance).
- The `record(entityId=id, displayName=name, dimension="dt.smartscape.<node_type_lowercase>")` pattern creates a clickable entity link in the table. The IO app detects this record shape and sends the correct navigation intent automatically — no manual intent URL construction needed in screen context (see [entity-links](../dashboards-platform/entity-links.md) for the dashboard equivalent).
- Always include `id` in `fieldsAdd` alongside the record so lookups can join on it.
- Additional columns can use `lookups` in `dqlQuery` to join metric data.

To discover the edges for your extension's entity type, run:
```dql
smartscapeEdges "*"
| filter source_type == "<YOUR_NODE_TYPE>" or target_type == "<YOUR_NODE_TYPE>"
| dedup type, source_type, target_type
```
Use `direction:"forward"` for edges where the current entity is the source, `direction:"backward"` where it is the target.

**Example (DB2):** `DB_DATABASE_MEMBER_DB2` uses edge `runs_on` → `DB_INSTANCE_DB2` (forward); `DB_INSTANCE_DB2` traverses backward via the same edge to reach its members.
