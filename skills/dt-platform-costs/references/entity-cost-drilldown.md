# Entity-Based Cost Drill-Down

After identifying which billing capabilities drive costs (using
[cost-estimations.md](cost-estimations.md)), drill down to find which specific
entities — applications, hosts, synthetic tests, clusters — are responsible.

## Contents

- [Workflow](#workflow)
- [Common Principles](#common-principles)
- [Smartscape and Classic Entity Fields](#smartscape-and-classic-entity-fields)
- [Entity Field Quick-Lookup](#entity-field-quick-lookup)
- [Entity IDs in Results](#entity-ids-in-results)
- [Drill-Down Query Templates](#drill-down-query-templates)
- [Non-Entity Categories](#non-entity-categories)
- [Best Practices](#best-practices)

## Workflow

When the user asks to drill down into a specific billing capability (e.g.,
"which app drives my RUM cost?", "top hosts by Full-Stack cost"):

1. **Sample first** — Run `| limit 3` (no `| fields` clause) on the target BUE
   event type to discover available entity fields. NEVER guess field names.
   Entity fields use `dt.smartscape.*` or `dt.smartscape_source.*` prefixes (`dt.entity.*` on older events), not intuitive names.
2. **Look up the entity field** — Consult the
   [Entity Field Quick-Lookup](#entity-field-quick-lookup)
   to confirm the correct group-by field for the category.
3. **Run the drill-down query** — Use the template from
   [Drill-Down Query Templates](#drill-down-query-templates).
4. **Resolve names after aggregation** — on typed `dt.smartscape.*` or
   `dt.entity.*` fields, add names with `getNodeName()` and fall back to the ID
   (e.g. `| fieldsAdd host_name = coalesce(getNodeName(dt.smartscape.host), toString(dt.smartscape.host))`).
   **Do not** use `entityName()` or `entityAttr()` — those classic
   entity-model functions are deprecated. See
   [Entity IDs in Results](#entity-ids-in-results).
5. **For capabilities without entity attribution** (Retain, Ingest for
   Logs/Events/Files, Query types) — use `usage.bucket` for bucket-level
   breakdown or `dt.cost.costcenter` for cost center breakdown. For Query
   types, follow [query-cost-attribution.md](query-cost-attribution.md).

## Common Principles

1. **BUE is billable truth** — Always use `BILLING_USAGE_EVENT` for entity
   drill-down. Entity fields (`dt.smartscape.*`, `dt.entity.*`) are on BUE, not QEE.

2. **Sample first** — Before building any drill-down query, run
   `| limit 3` (without `| fields`) on the target BUE event type to discover
   available fields. BUE entity fields use `dt.smartscape.*`, `dt.smartscape_source.*` or `dt.entity.*` prefixes — NOT
   intuitive names like `application.name`, `host.name`, or `monitor.name`.
   Always sample to verify actual field names before grouping.

3. **Dedup billing events** — Use `| dedup event.id` for single-type queries
   (all templates below filter to one `event.type`). See
   [Billing Event Deduplication](billing-capabilities.md#billing-event-deduplication).

4. **Rolling windows are acceptable here** — Investigation queries use
   `from: -7d` or `from: -30d` for diagnostic analysis. For billing totals
   that must match the Account Management Portal, use explicit UTC midnight
   boundaries per [billing-capabilities.md § Billing Timeframe Boundaries](billing-capabilities.md#billing-timeframe-boundaries).

> **CRITICAL: Sample before grouping.** Before building any entity drill-down
> query, run `| limit 3` (without `| fields`) on the target BUE event type to
> verify actual field names. BUE entity fields use `dt.smartscape.*`, `dt.smartscape_source.*` or `dt.entity.*` prefixes —
> NOT intuitive names like `application.name`, `host.name`, or `monitor.name`.
> Never guess field names.

## Smartscape and Classic Entity Fields

BUEs carry entity IDs in type-specific `dt.smartscape.*` fields (for example
`dt.smartscape.host`) and, on some event types (Security Posture Management and Database
Monitoring), in the generic `dt.smartscape_source.id` / `dt.smartscape_source.type` pair. The
generic pair names the billed entity and its entity type, so it can cover several entity types
in one field. Group by the field the [Quick-Lookup](#entity-field-quick-lookup) lists for the
category. Use `dt.smartscape_source.id` together with `dt.smartscape_source.type` only where the
Quick-Lookup lists it, or where the sample shows no type-specific `dt.smartscape.*` field for
the category.

The classic `dt.entity.*` fields are deprecated, and older events may carry only the classic
field. Don't merge the two ID formats in one grouping: they can differ (for example
`K8S_NODE-…` and `KUBERNETES_NODE-…`), so one entity would end up in two groups.

**Windows that span both formats.** A null row in the smartscape grouping pools every event that
carries only the classic field, and it can crowd real entities out of `limit 20`. Split the
query instead:

1. Add `| filter isNotNull(<smartscape field>)` before `summarize` to rank the smartscape IDs.
2. Add `| filter isNull(<smartscape field>)` and group by the classic field from the
   **Older Events** column to rank the older events.

Present the two rankings separately and state each one's share of the total. They cover
different periods and ID formats, so don't add up rows across them as if they were one entity.

The Real User Monitoring template groups by `dt.entity.*` fields, and Third-Party Synthetic API
Ingestion has no smartscape replacement, so it also stays on `dt.entity.external_synthetic_test`.

## Entity Field Quick-Lookup

| BUE Category | Entity / Group-By Field(s) | Older Events |
|---|---|---|
| Full-Stack Monitoring | `dt.smartscape.host` | `dt.entity.host` |
| Infrastructure Monitoring | `dt.smartscape.host` | `dt.entity.host` |
| Foundation & Discovery | `dt.smartscape.host` | `dt.entity.host` |
| Code Monitoring | `dt.smartscape.host`, `k8s.cluster.uid`, `k8s.namespace.name` | `dt.entity.host` |
| Runtime Application Protection | `dt.smartscape.host` | `dt.entity.host` |
| Runtime Vulnerability Analytics | `dt.smartscape.host` | `dt.entity.host` |
| Real User Monitoring | `dt.entity.application`, `dt.entity.device_application`, `device.type` | — |
| Real User Monitoring with Session Replay | `dt.entity.application`, `dt.entity.device_application`, `device.type` | — |
| Real User Monitoring Property | `dt.entity.application`, `dt.entity.device_application`, `device.type` | — |
| Browser Monitor or Clickpath | `dt.smartscape.browser_monitor` | `dt.entity.synthetic_test` |
| HTTP Monitor | `dt.smartscape.http_monitor` | `dt.entity.http_check` |
| Third-Party Synthetic API Ingestion | `dt.entity.external_synthetic_test` | — |
| Kubernetes Platform Monitoring | `dt.smartscape.k8s_cluster`, `dt.smartscape.k8s_namespace` | `dt.entity.kubernetes_cluster`, `dt.entity.cloud_application_namespace` |
| Security Posture Management | `dt.smartscape_source.id`, `dt.smartscape_source.type`, `dt.smartscape.k8s_cluster` | `dt.entity.kubernetes_cluster`, `dt.entity.kubernetes_node` |
| Automation Workflow | `workflow.id`, `workflow.title`, `workflow.owner` | — |
| AppEngine Functions - Small | `workflow.id`, `function.id`, `dt.app.id` | — |
| AI Units | `workflow.id`, `workflow.execution.id`, `tool` (optional), `dt.app.id` (optional), `conversation_id` (optional) | — |
| AI Function Standard Call | `workflow.id`, `workflow.execution.id`, `tool` (optional), `dt.app.id` (optional), `conversation_id` (optional) | — |
| Database Monitoring | `dt.smartscape_source.id`, `dt.smartscape_source.type` | — |

For categories **without** entity attribution, see
[Non-Entity Categories](#non-entity-categories) below.

## Entity IDs in Results

Drill-down queries return entity IDs. How to present them depends on the
field type:

- **Typed `dt.smartscape.*` and `dt.entity.*` fields** — resolve names with
  `getNodeName()`. Pass the typed field: the entity type is read from the field
  name. Apply it **after** `summarize` / `limit` so the lookup runs only on the
  top-N rows — node lookups make the query slower and more expensive.
- **`dt.smartscape_source.id`** — a generic ID field, so `getNodeName()` returns
  `null` on it without an error. Present the ID together with
  `dt.smartscape_source.type`.

Billing events are historical, so a billed entity may no longer exist and its
name may not resolve. Fall back to the ID, so every row stays identifiable:
`coalesce(getNodeName(<field>), toString(<field>))`.

> ⛔ **Do not use `entityName()` or `entityAttr()`.** These classic
> entity-model functions are deprecated and not available on every tenant.
> Aggregating or grouping on either ID type (`by: {dt.smartscape.host}`,
> `countDistinct(dt.smartscape.host)`) is fine.

**Example — Host drill-down with names resolved after aggregation:**

```dql-template
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "Full-Stack Monitoring"
| dedup event.id
| summarize total_gib_hours = sum(billed_gibibyte_hours),
    by: {dt.smartscape.host}
| sort total_gib_hours desc
| limit 20
| fieldsAdd host_name = coalesce(getNodeName(dt.smartscape.host), toString(dt.smartscape.host))
```

## Drill-Down Query Templates

The templates group by `dt.smartscape.*` fields. For older events without them, see
[Smartscape and Classic Entity Fields](#smartscape-and-classic-entity-fields).

### Host Monitoring (Full-Stack, Infrastructure, Foundation)

#### All-Hosts Ranking (Unrated / No Rate Card)

```dql-template
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "<Full-Stack Monitoring | Infrastructure Monitoring | Foundation & Discovery>"
| dedup event.id
| summarize total_usage = sum(<billed_gibibyte_hours | billed_host_hours>),
    by: {dt.smartscape.host}
| sort total_usage desc
| limit 20
```

> Within one `event.type` this ranking sorts by the billed field (the weight is constant).
>
> Use `billed_gibibyte_hours` for Full-Stack, `billed_host_hours` for
> Infrastructure and Foundation. See
> [billing-event-types.md](billing-event-types.md) for the correct billed
> field per event type.

**Rated path:** When a rate card is available, name the summarize output
`billable_usage` instead of `total_usage` — the join reads that field, raw and
unconverted — and keep `event.type` in the group-by, because the join matches on it:
`| summarize billable_usage = sum(<billed field>), by: {dt.smartscape.host, event.type}`.
Then append the rate-card join from
[cost-estimations.md § Price Source Resolution](cost-estimations.md#price-source-resolution),
then sort with `isNull(estimated_cost) asc, estimated_cost desc`. For output rules and disclaimer wording, see
[cost-estimations.md § Output Rules for Rated Path](cost-estimations.md#output-rules-for-rated-path).

### RUM (Real User Monitoring)

```dql-template
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "<Real User Monitoring | Real User Monitoring with Session Replay | Real User Monitoring Property>"
| dedup event.id
| summarize total_sessions = sum(<billed_sessions | billed_replay_sessions | billed_property_sessions>),
    by: {dt.entity.application, device.type}
| sort total_sessions desc
| limit 20
```

> Use `dt.entity.device_application` instead of `dt.entity.application` for
> mobile app breakdown. Use `billed_sessions` for RUM, `billed_replay_sessions`
> for Session Replay, `billed_property_sessions` for RUM Property.

### Synthetic Monitoring

**Browser Monitor or Clickpath:**

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "Browser Monitor or Clickpath"
| dedup event.id
| summarize total_actions = sum(billed_synthetic_action_count),
    by: {dt.smartscape.browser_monitor}
| sort total_actions desc
| limit 20
```

**HTTP Monitor:**

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "HTTP Monitor"
| dedup event.id
| summarize total_requests = sum(billed_http_request_count),
    by: {dt.smartscape.http_monitor}
| sort total_requests desc
| limit 20
```

### Kubernetes Platform Monitoring

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "Kubernetes Platform Monitoring"
| dedup event.id
| summarize total_pod_hours = sum(billed_pod_hours),
    by: {dt.smartscape.k8s_cluster, dt.smartscape.k8s_namespace}
| sort total_pod_hours desc
| limit 20
```

### Security Posture Management

SPM has no billed field — count distinct analysed resources per hour:

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "Security Posture Management"
| dedup event.id
| summarize usage = count(),
    by: {dt.smartscape_source.id, dt.smartscape_source.type, dt.smartscape.k8s_cluster, k8s.cluster.name}
| sort usage desc
```

After `dedup event.id`, every row is one resource in one hour, so `count()` already gives host-hours (`usage`). `k8s.cluster.name` is user-defined and not unique, so key on `dt.smartscape.k8s_cluster`. Non-K8s SPM variants (CSPM, VSPM, XSPM) may have null cluster fields; group them by `dt.smartscape_source.type`.

> Older `event.version` `1.0.0` events may carry only `dt.entity.kubernetes_node` / `dt.entity.kubernetes_cluster`. If the result shows a null `dt.smartscape_source.id` row, re-run grouped by those classic fields. Don't merge the two ID formats in one grouping.

### Security (Runtime Application Protection / Vulnerability Analytics)

```dql-template
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "<Runtime Application Protection | Runtime Vulnerability Analytics>"
| dedup event.id
| summarize total_gib_hours = sum(billed_gibibyte_hours),
    by: {dt.smartscape.host}
| sort total_gib_hours desc
| limit 20
```

### Code Monitoring

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "Code Monitoring"
| dedup event.id
| summarize total_container_hours = sum(billed_container_hours),
    by: {dt.smartscape.host, k8s.namespace.name}
| sort total_container_hours desc
| limit 20
```

### Automation Workflow

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "Automation Workflow"
| dedup event.id
| fieldsAdd hour = bin(timestamp, 1h)
| summarize hourly_wf = countDistinct(workflow.id), by: {workflow.id, workflow.title, workflow.owner, hour}
| summarize total_workflow_hours = sum(hourly_wf),
    by: {workflow.id, workflow.title, workflow.owner}
| sort total_workflow_hours desc
| limit 20
```

> For full workflow cost attribution (query scan + AppEngine + workflow-hours + AI),
> see [workflow-total-cost.md](workflow-total-cost.md).

### AppEngine AI Invocations

**AI Function Standard Call** (non-LLM tool calls triggered by AI, `billed_invocations`):

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "AI Function Standard Call"
| dedup event.id
| summarize total_invocations = sum(billed_invocations),
    by: {workflow.id, dt.app.id, tool}
| sort total_invocations desc
| limit 20
```

**AI Units** (AI/LLM usage, `usage.quantity.billable`):

```dql
fetch dt.system.events, from: -7d
| filter event.kind == "BILLING_USAGE_EVENT"
| filter event.type == "AI Units"
| dedup event.id
| summarize total_units = sum(`usage.quantity.billable`),
    by: {workflow.id, dt.app.id, tool}
| sort total_units desc
| limit 20
```

> `tool` identifies the specific tool invoked (e.g. `"execute-dql"`, `"operator"`). Use
> `conversation_id` as an additional group-by to isolate costs by AI conversation.

## Non-Entity Categories

These BUE categories lack entity attribution fields. Use alternative group-by
fields:

| Category | Group-By Approach |
|---|---|
| All **Retain** types | `usage.bucket` for bucket-level breakdown; `dt.cost.costcenter` for cost center |
| All **Ingest** types (Logs, Events, Files) | `usage.bucket` or `dt.cost.costcenter` |
| **Metrics Ingest** | `monitoring_source` (fullstack vs infrastructure); `dt.cost.costcenter` via `expand` (see [cost-allocation.md](cost-allocation.md)). For per-metric-key drill-down, see [metrics-ingest-optimization.md](metrics-ingest-optimization.md) |
| All **Query** types | `client.source` / `client.application_context` — see [query-cost-attribution.md](query-cost-attribution.md) |
| **Data Egress** | `dt.openpipeline.forwarding.config_id`, `dt.openpipeline.forwarding.datatype` |

## Best Practices

1. **Sample first** — verify field names with `| limit 3` before building
   drill-down queries. Entity fields use `dt.smartscape.*` prefixes (`dt.entity.*` on older events).
2. **Resolve names with `getNodeName()` on typed ID fields** — after
   aggregation, with a fallback to the ID. **Never** use the deprecated classic
   functions `entityName()` / `entityAttr()`. See
   [Entity IDs in Results](#entity-ids-in-results).
3. **Dedup every BUE aggregation** — `| dedup event.id` is safe here
   (single-type queries). See
   [Billing Event Deduplication](billing-capabilities.md#billing-event-deduplication).
4. **NEVER guess entity field names** — BUE events use `dt.smartscape.host`,
   `dt.smartscape.browser_monitor`, `dt.entity.application`, etc. — NOT `application.name`,
   `host.name`, or `monitor.name`. Always sample first or consult the
   [Entity Field Quick-Lookup](#entity-field-quick-lookup).
