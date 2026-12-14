# Dashboard patterns for Extensions 2.0

Entity links and DQL in `*.dashboard.json` files for Extensions 2.0: inventory navigation links, entity detail links, entity count tiles and metric tables, all on the smartscape entity graph. Use it with [dashboards-platform](../dashboards-platform.md) when building a dashboard, or to update an existing one that still uses `dt.entity.*`.

**Scope:** `*.dashboard.json` files only. Screen files (`*.screen.json`) handle entity navigation automatically via `interactiveRows: "id"` — no manual URL construction needed there.

---

## Contents
- [Finding the category and extension name](#finding-the-category-and-extension-name)
- [Finding the node type and smartscape field name](#finding-the-node-type-and-smartscape-field-name)
- [Linking entities via IO App intents (preferred)](#linking-entities-via-io-app-intents-preferred)
- [URL patterns (alternative)](#url-patterns-alternative)
- [Entity count tiles](#entity-count-tiles)
- [Metric tables with clickable entity links](#metric-tables-with-clickable-entity-links)
- [Reading node attributes](#reading-node-attributes)
- [Simple metric charts and honeycomb tiles](#simple-metric-charts-and-honeycomb-tiles)
- [Classic entity types without a smartscape node](#classic-entity-types-without-a-smartscape-node)
- [Auditing a dashboard for dt.entity references](#auditing-a-dashboard-for-dtentity-references)

---

## Finding the category and extension name

Both values come from `extension.yaml` — always read it before constructing any URL.

**Category** — look under the `keywords:` block for the entry prefixed with `category:`:

```yaml
keywords:
  - title:remote unix
  - category:compute      # ← this is <category>
  - tech:unix
  - vendor:other
```

Common values seen in practice: `compute`, `database`, `network`. Use whatever the yaml declares — do not guess.

**Extension name** — the `name:` field at the top of the yaml (strip any `custom:` prefix that may be present during development):

```yaml
name: custom:com.dynatrace.extension.remote-unix   # strip "custom:" → com.dynatrace.extension.remote-unix
```

The production URL always uses the bare `com.dynatrace.extension.*` form.

---

## Finding the node type and smartscape field name

**Node type** — look in the `extension/openpipeline/*.pipeline.json` file(s) ([topology-platform](../topology-platform.md)) for the `nodeType` field in each `smartscapeNode` processor. The `nodeIdFieldName` field gives the `dt.smartscape.*` dimension name:

```json
{
  "type": "smartscapeNode",
  "smartscapeNode": {
    "nodeType": "DB_INSTANCE_DB2",
    "nodeIdFieldName": "dt.smartscape.db_instance_db2"
  }
}
```

If the extension has no pipeline file, check the inventory screen file (`*.screen.json` with `"type": "InvExTypeDefinition"`). The `metadata.nodeType` field gives the exact string.

**Smartscape field name** — the `dt.smartscape.*` dimension key is the node type lowercased with underscores preserved, matching `nodeIdFieldName` exactly:

| Node type | `dt.smartscape.*` field |
|---|---|
| `REMOTE_UNIX_HOST` | `dt.smartscape.remote_unix_host` |
| `DB_INSTANCE_DB2` | `dt.smartscape.db_instance_db2` |
| `DB_INSTANCE_MYSQL` | `dt.smartscape.db_instance_mysql` |

Verify the field exists before using it:
```dql
smartscapeNodes DB_INSTANCE_DB2
| limit 1
| fields id
```

---

## Linking entities via IO App intents (preferred)

**Context:** The IO App (`dynatrace.infraops`) exposes two intent endpoints for navigating to entity detail and inventory screens. These are simpler than direct URL construction — no category or extension name required — and are the preferred approach for dashboards.

**Screen vs dashboard distinction:**

| Context | Approach |
|---|---|
| Screen or document (`*.screen.json`) | `record(entityId=id, displayName=name, dimension="dt.smartscape.<type>")` (confirmed for entity-details screens; unconfirmed for dashboard documents) — the IO app detects this record shape and sends the correct navigation intent automatically. See [convert-classic → Related-entities tab using traverse](../screens-platform/convert-classic.md). |
| Dashboard (`*.dashboard.json`) or any non-screen context | Intent links (this section) |

### IO App intent IDs

| Intent | Navigates to | Required payload |
|---|---|---|
| `view_smartscape_technology_details` | Entity detail screen | `{ "extensionNodeId": "<smartscape-node-id>" }` |
| `view_smartscape_technology_inventory` | Entity inventory list | `{ "extensionNodeType": "<NODE_TYPE>" }` |

### Intent link URL format

```
/ui/intent/dynatrace.infraops/<intent_id>#<payload>
```

URL encoding is optional but recommended — it prevents misinterpretation when node IDs or type names contain special characters.

### Entity detail intent links in DQL tables

Replace the direct URL approach with:

```dql-template
timeseries {...}, by: {`dt.smartscape.db_instance_db2`}
| fieldsAdd entity_name = getNodeName(`dt.smartscape.db_instance_db2`)
| fieldsAdd node_id     = toString(getNodeField(`dt.smartscape.db_instance_db2`, "id"))
| fieldsAdd entity_url  = concat("/ui/intent/dynatrace.infraops/view_smartscape_technology_details#{\"extensionNodeId\":\"", node_id, "\"}")
| fieldsAdd entity      = concat("[", entity_name, "](", entity_url, ")")
```

The `entity` column still requires `"value": "markdown"` in `columnTypeOverrides` — same as the direct URL approach.

### Inventory intent links in markdown tiles

```markdown
[DB2 Instances](/ui/intent/dynatrace.infraops/view_smartscape_technology_inventory#{"extensionNodeType":"DB_INSTANCE_DB2"})
```

Use `$TenantUrl` prefix for absolute links in dashboard markdown tiles:

```
$TenantUrl/ui/intent/dynatrace.infraops/view_smartscape_technology_inventory#{"extensionNodeType":"DB_INSTANCE_DB2"}
```

---

## URL patterns (alternative)

The direct URL approach below is an alternative when you need full control over the destination path. The [intent links above](#linking-entities-via-io-app-intents-preferred) are preferred for entity navigation.

### Inventory list link (markdown tile)

Use in markdown tiles to navigate to the entity list (all entities of this type):

```
$TenantUrl/ui/apps/dynatrace.infraops/smartscape/<category>/<extension_name>/<NODETYPE>-inventory
```

Example (DB2 — category `database`, three node types):

```markdown
* [DB2 Database Instance]($TenantUrl/ui/apps/dynatrace.infraops/smartscape/database/com.dynatrace.extension.sql-db2/DB_INSTANCE_DB2-inventory)
* [DB2 Database Member]($TenantUrl/ui/apps/dynatrace.infraops/smartscape/database/com.dynatrace.extension.sql-db2/DB_DATABASE_MEMBER_DB2-inventory)
* [DB2 Tablespace]($TenantUrl/ui/apps/dynatrace.infraops/smartscape/database/com.dynatrace.extension.sql-db2/DB_TABLESPACE_DB2-inventory)
```

**Rules:**
- `$TenantUrl` is a dashboard variable — use it as-is; don't hardcode the tenant.
- Node type is **uppercase** in the path, matching `nodeType` exactly.
- Each entity type gets its own link.

### Entity detail link (DQL data tile — clickable row)

Use in a `data` tile's DQL when building a clickable entity column. The URL is a **relative path** — no `$TenantUrl` prefix:

```
/ui/apps/dynatrace.infraops/smartscape/<category>/<extension_name>/<NODETYPE>-inventory?detailsId=<entity_id>
```

`entity_id` must be a **string**. Extract it with `toString(getNodeField(...))`:

```dql-snippet
| fieldsAdd entity_id = toString(getNodeField(`dt.smartscape.db_instance_db2`, "id"))
| fieldsAdd entity_url = concat("/ui/apps/dynatrace.infraops/smartscape/database/com.dynatrace.extension.sql-db2/DB_INSTANCE_DB2-inventory?detailsId=", entity_id)
```

> **Important:** `getNodeField()` returns a `SmartscapeId` type. Passing a `SmartscapeId` directly to `concat()` will error: *"This parameter of the `concat()` function should be a number or a string, but was a smartscape id."* Always wrap in `toString()`.

See the [full clickable-link pattern](#metric-tables-with-clickable-entity-links) below for the complete query.

---

## Entity count tiles

Replaces `fetch \`dt.entity.*\` | summarize count()` with `smartscapeNodes`:

```dql-snippet
// Before — deprecated
fetch `dt.entity.remote_unix:host`
| summarize count()
```

```dql
// After
smartscapeNodes REMOTE_UNIX_HOST
| summarize count()
```

Use one tile per entity type. The visualization, thresholds, and `querySettings` blocks are unchanged.

---

## Metric tables with clickable entity links

A `data` tile showing per-entity metrics with a clickable entity name column. The full DQL pipeline:

```dql
timeseries {
  metric1 = avg(`ext.metric_a`),
  metric2 = avg(`ext.metric_b`)
},
by: {`dt.smartscape.db_instance_db2`}
| fieldsAdd entity_name = getNodeName(`dt.smartscape.db_instance_db2`)
| fieldsAdd entity_id   = toString(getNodeField(`dt.smartscape.db_instance_db2`, "id"))
| fieldsAdd entity_url  = concat("/ui/apps/dynatrace.infraops/smartscape/database/com.dynatrace.extension.sql-db2/DB_INSTANCE_DB2-inventory?detailsId=", entity_id)
| fieldsAdd entity      = concat("[", entity_name, "](", entity_url, ")")
| fieldsAdd `Metric A`  = arrayLast(metric1)
| fieldsAdd `Metric B`  = arrayLast(metric2)
| sort entity_name asc
| fields entity, `Metric A`, `Metric B`
| limit 20
```

The `entity` column must be declared as `"value": "markdown"` in `visualizationSettings.table.columnTypeOverrides` for the link to render:

```json
"columnTypeOverrides": [
  {
    "id": 123456,
    "fields": ["entity"],
    "value": "markdown"
  }
]
```

**Rules:**
- `getNodeName()` replaces the deprecated `entityName()` function.
- `by: {`dt.smartscape.*`}` replaces the deprecated `by: {`dt.entity.*`}`.
- `entity_id` must be produced with `toString(getNodeField(`dt.smartscape.*`, "id"))` — the `SmartscapeId` type returned by `getNodeField` cannot be passed to `concat()` without `toString()`.
- The `entity_url` path is relative (no `$TenantUrl`); the tenant prefix is added automatically by the dashboard renderer.

---

## Reading node attributes

Use `getNodeField()` to read any field stored on a smartscape node — replaces the deprecated `entityAttr()` function:

```dql-snippet
// Before — deprecated
| fieldsAdd version = entityAttr(`dt.entity.sql:db2_instance`, "ServiceLevel")

// After
| fieldsAdd version = getNodeField(`dt.smartscape.db_instance_db2`, "db.instance.version")
```

The field name is the `fieldName` key from the `fieldsToExtract` array in the `smartscapeNode` processor in the pipeline file. Look it up there — the mapping from classic attribute key to smartscape field name is always declared explicitly:

```json
{
  "fieldName": "db.instance.version",
  "referencedFieldName": "service_level"
}
```

`getNodeField()` returns a typed value (string, number, or `SmartscapeId` depending on the field). String and number fields can be used directly in `fields`, `sort`, and display contexts. `SmartscapeId` fields require `toString()` before `concat()`.

---

## Simple metric charts and honeycomb tiles

When a `data` tile queries metrics split by entity but does not need a clickable link — just entity name display — only two fields need updating:

```dql-snippet
// Before
timeseries avg(ext.metric), by: { `dt.entity.remote_unix:host` }
| fieldsAdd name = entityName(`dt.entity.remote_unix:host`)
| fieldsRemove `dt.entity.remote_unix:host`
```

```dql
// After
timeseries avg(ext.metric), by: {`dt.smartscape.remote_unix_host`}
| fieldsAdd name = getNodeName(`dt.smartscape.remote_unix_host`)
| fieldsRemove `dt.smartscape.remote_unix_host`
```

The downstream `fieldsAdd` (e.g. `arrayAvg`, `arrayLast`) and visualization settings are unchanged.

---

## Classic entity types without a smartscape node

Some classic entity types (e.g. `sql:db2_host`) do not have a dedicated smartscape node. In the smartscape migration, metrics that were attributed to that entity are re-attached to a parent or sibling node via the `enrichment` processor in the pipeline file.

To find where those metrics land, look for the enrichment processor whose `matcher` pattern covers the metric key:

```json
{
  "id": "DB_INSTANCE_DB2_metrics_enrichment",
  "matcher": "isNotNull(device.name) and isNotNull(device.port) and matchesValue(metric.key, \"db2*\")",
  "smartscapeNode": {
    "nodeType": "DB_INSTANCE_DB2",
    "nodeIdFieldName": "dt.smartscape.db_instance_db2"
  }
}
```

Replace the old entity field with the enrichment target's `nodeIdFieldName`:

```dql-snippet
// Before — sql:db2_host has no smartscape node
timeseries avg(`db2.cpu_usage_total`), by: {`dt.entity.sql:db2_host`}
| fieldsAdd name = entityName(`dt.entity.sql:db2_host`)
| fieldsRemove `dt.entity.sql:db2_host`
```

```dql
// After — use the instance node that absorbs host metrics
timeseries avg(`db2.cpu_usage_total`), by: {`dt.smartscape.db_instance_db2`}
| fieldsAdd name = getNodeName(`dt.smartscape.db_instance_db2`)
| fieldsRemove `dt.smartscape.db_instance_db2`
```

---

## Auditing a dashboard for dt.entity references

Before making changes, grep the dashboard file for all legacy references:

```
grep -n "dt\.entity" extension/documents/*.dashboard.json
```

Every hit is a candidate for one of these replacements:

| Location | Old pattern | New pattern |
|---|---|---|
| `query` field (fetch) | `fetch \`dt.entity.*\`` | `smartscapeNodes <NODETYPE>` |
| `query` field (by clause) | `by: {`dt.entity.*`}` | `by: {`dt.smartscape.*`}` |
| `query` field (entityName) | `entityName(\`dt.entity.*\`)` | `getNodeName(\`dt.smartscape.*\`)` |
| `query` field (entityAttr) | `entityAttr(\`dt.entity.*\`, "Attr")` | `getNodeField(\`dt.smartscape.*\`, "field.name")` — look up field name in the pipeline file |
| `query` field (entity id ref) | `` `dt.entity.*` `` used as the entity ID | `toString(getNodeField(\`dt.smartscape.*\`, "id"))` |
| Markdown content | Old `technology/<category>/<name>/<type>` URL | New `smartscape/<category>/<name>/<NODETYPE>-inventory` URL |

After replacing, verify each modified query runs correctly (see [fix-queries](../screens-platform/fix-queries.md#verifying-a-query)).
