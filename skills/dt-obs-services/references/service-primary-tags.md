# Filtering Services by Primary Tags

How to find and filter services by their primary Grail tags (`primary_tags.<key>`). Segments
filter services the same way: through the primary tags on service metrics, not on the `SERVICE`
node (see [Segments](#segments)).

## Contents

- [Where Primary Tags Live for Services](#where-primary-tags-live-for-services)
- [Good and Bad Primary Tags](#good-and-bad-primary-tags)
- [Inbound Service Metrics](#inbound-service-metrics)
- [Query: Services with a Primary Tag (Request Metric Only)](#query-services-with-a-primary-tag-request-metric-only)
- [Query: Services with a Primary Tag (All Inbound Metrics)](#query-services-with-a-primary-tag-all-inbound-metrics)
- [Optional: Using the Result as a Sub-Query (Usually Not Needed)](#optional-using-the-result-as-a-sub-query-usually-not-needed)
- [Segments](#segments)
- [Discover Primary Tag Keys and Values](#discover-primary-tag-keys-and-values)
- [Service Name](#service-name)
- [Troubleshooting](#troubleshooting)

---

## Where Primary Tags Live for Services

Primary tags are customer-selected tags that Dynatrace attaches to telemetry as `primary_tags.<key>`
fields (for example `primary_tags.team`, `primary_tags.environment`).

For services, **primary tags are not available on the `SERVICE` Smartscape node**. A
`smartscapeNodes "SERVICE" | filter primary_tags.<key> == ...` query returns nothing. Primary tags
are available as **dimensions on all `dt.service.*` metrics** (and on spans). To filter services by a
primary tag, query a service metric, filter on the tag, and group by `dt.smartscape.service` and
`dt.service.name`. **The `timeseries` query alone is the answer** — it already returns the service
ID, the service name, and any other dimension you add to `by:` (e.g. `k8s.namespace.name`). No
Smartscape node lookup or join is needed.

**Only services with data in the query timeframe are found.** A service that received no traffic
in the timeframe produces no metric series and is missing from the result. Widen `from:` (e.g.
`-7d`) to include services with little or no recent traffic.

---

## Good and Bad Primary Tags

Primary tags are the environment-wide way to divide data by team, application, or stage. They are
set once at the source and then appear on every signal: logs, spans, and metrics, including all
`dt.service.*` metrics. The same tag can drive Segments, IAM policies, and bucket routing, so a
well-chosen key pays off everywhere.

**Do:**

- Use a few organization-wide keys with a small, stable set of values, for example
  `primary_tags.team`, `primary_tags.application`, `primary_tags.stage`, or
  `primary_tags.cost_center`.
- Set them at the source: OneAgent host or process configuration, Kubernetes labels, cloud
  provider tags, or OpenTelemetry resource attributes. Use central enrichment rules or
  OpenPipeline only where the source cannot carry the tag.
- Keep one key and one spelling per concept. When different sources carry the same concept, map
  them to one key, for example `aws.tags.env`, `azure.tags.env`, and `gcp.labels.env` to
  `primary_tags.env`.

**Don't:**

- Use two keys for the same concept, such as `primary_tags.app` on some services and
  `primary_tags.application` on others. Every filter then needs both.
- Mix the spelling of values, such as `Team-UI` and `team-easytrade`. A `==` filter is
  case-sensitive: `primary_tags.team == "team-ui"` does not match `Team-UI`. Use
  `matchesValue(primary_tags.team, "team-ui")` when the spelling is not consistent.
- Put per-instance or fast-changing values in a primary tag, such as a version, host, pod, or
  build number. The tag becomes a dimension on every service metric, and these values already
  have their own fields (`deployment.release_version`, `k8s.workload.name`, `dt.process_group.id`).
- Pack several values into one, such as `prod;team=checkout`. Use one key per concept.
- Expect classic manual or auto-tags to show up as `primary_tags.<key>`. Classic tags are not
  primary tags.

---

## Inbound Service Metrics

The work a service receives is counted in one of four inbound metric families:

| Metric | Inbound work | Typical services |
|--------|--------------|------------------|
| `dt.service.request.count` | Requests (HTTP, RPC, …) | Most OneAgent and OpenTelemetry services |
| `dt.service.faas_invoke.count` | Function-as-a-Service invocations | AWS Lambda, Azure Functions, Google Cloud Functions |
| `dt.service.messaging.receive.count` | Messages received from queues or topics | Message consumers |
| `dt.service.request.service_mesh.count` | Requests received through a service mesh ingress (e.g. Istio/Envoy sidecar) | Services in a mesh, including services without OneAgent or OpenTelemetry that Dynatrace sees only through the mesh |

Use **all four** to find every service with a tag. Some services only emit one of them. For example,
an OpenTelemetry message consumer can have `dt.service.messaging.receive.count` without any
`dt.service.request.count`, and a mesh service without OneAgent has only
`dt.service.request.service_mesh.count`.

**Do not add the counts together.** For many services the same inbound call is counted in more
than one metric. For example, a OneAgent-monitored Lambda function reports the same invocation in
both `dt.service.faas_invoke.count` and `dt.service.request.count`, and a OneAgent Kafka consumer
reports the same message in `dt.service.messaging.receive.count` and `dt.service.request.count`.
Show the metrics as separate columns instead.

**Service mesh services can be separate services.** Dynatrace can detect a mesh ingress as its own
`SERVICE` (for example `details.bookinfo`, named `<service>.<namespace>`), next to the OneAgent
service of the same workload (`details`). The same request then appears under two different
services. Such mesh services may also lack dimensions like `k8s.workload.name` or primary tags, so
a tag filter can miss them even though the instrumented service behind them matches.

---

## Query: Services with a Primary Tag (Request Metric Only)

Covers the most common case — services that handle requests and are instrumented with OneAgent or
OpenTelemetry. It misses FaaS-only, messaging-only, and mesh-only services:

```dql
timeseries requests = sum(dt.service.request.count, scalar: true),
  by: {dt.smartscape.service, dt.service.name},
  filter: { primary_tags.environment == "production" },
  from: -2h
| sort dt.service.name
```

- Put the tag condition in the `timeseries` `filter:` parameter — it is applied before aggregation
  and is cheaper than a later `| filter`.
- Add the tag to `by:` (e.g. `by: {dt.smartscape.service, primary_tags.environment}`) to see the
  tag values per service.

---

## Query: Services with a Primary Tag (All Inbound Metrics)

Query all four inbound metrics in **one** `timeseries` command with `union: true`:

```dql
timeseries {
    requests          = sum(dt.service.request.count, scalar: true),
    faas_invocations  = sum(dt.service.faas_invoke.count, scalar: true),
    messages_received = sum(dt.service.messaging.receive.count, scalar: true),
    mesh_requests     = sum(dt.service.request.service_mesh.count, scalar: true)
  },
  by: {dt.smartscape.service, dt.service.name},
  filter: { primary_tags.environment == "production" },
  union: true,
  from: -2h
| sort dt.service.name
```

- **`union: true` is required.** By default (`union: false`), a `timeseries` with several metrics
  returns only the dimension combinations that exist in **every** metric — it behaves like an
  inner join. A service with only `dt.service.request.count` is dropped because it has no
  `dt.service.faas_invoke.count` series, and the result is usually empty or close to empty.
- With `union: true` each service is returned **once**, with `null` for metrics it does not emit,
  so no deduplication is needed.
- The `filter:` condition applies to all four metrics.

---

## Optional: Using the Result as a Sub-Query (Usually Not Needed)

> **You normally do not need this.** The `timeseries` queries above already return everything
> needed to list and filter services by primary tag: `dt.smartscape.service`, `dt.service.name`,
> the counts, and any additional metric dimension in `by:`. Do **not** add a Smartscape node lookup
> or a spans join by default. The two queries below only show how the metric result *can* be
> combined with other data, for the rare case where a field that is not a metric dimension is
> required (e.g. to `traverse` the topology from the services, or to analyze individual spans).

**Smartscape `SERVICE` nodes.** Give `smartscapeNodes` the **same `from:`** as the sub-query:
without it, `smartscapeNodes` only returns nodes from its default timeframe (the last 2 hours), and
services with older traffic in the sub-query are dropped.

```dql
smartscapeNodes "SERVICE", from: -2h
| filter id in [
    timeseries {
        requests          = sum(dt.service.request.count, scalar: true),
        faas_invocations  = sum(dt.service.faas_invoke.count, scalar: true),
        messages_received = sum(dt.service.messaging.receive.count, scalar: true),
        mesh_requests     = sum(dt.service.request.service_mesh.count, scalar: true)
      },
      by: {dt.smartscape.service},
      filter: { primary_tags.environment == "production" },
      union: true,
      from: -2h
    | fields dt.smartscape.service
  ]
| fields id, name
```

**Spans.** The same `dt.smartscape.service in [ … ]` sub-query also filters other data. For
request counts and failures per service, prefer the `dt.service.request.*` metrics; query spans
only when you need span-level detail:

```dql
fetch spans, from: -2h
| filter dt.smartscape.service in [
    timeseries requests = sum(dt.service.request.count, scalar: true),
      by: {dt.smartscape.service},
      filter: { primary_tags.environment == "production" },
      from: -2h
    | fields dt.smartscape.service
  ]
| filter request.is_root_span == true
| summarize {requests = count(), failures = countIf(request.is_failed == true)}, by: {dt.service.name}
```

---

## Segments

Segments filter data by primary tags in the same way. A **Data (all types)** include such as
`primary_tags.team = $primary_tags.team` matches the team's logs, spans, and metrics, but not its
`SERVICE` nodes, because those carry no primary tags. To include the services, use the service
metrics as the source of a Segment variable. They carry both the primary tag and the service ID.
Restrict the query to the `dt.service.*` metrics: the variable query runs whenever the Segment is
used, and without the restriction it reads every metric series that carries the tag:

```dql
metrics
| filter startsWith(metric.key, "dt.service.") and isNotNull(dt.smartscape.service)
| filter isNotNull(primary_tags.team) and primary_tags.team != ""
| fields primary_tags.team, dt.smartscape.service
| summarize by: primary_tags.team, dt.smartscape.service = collectDistinct(dt.smartscape.service)
| sort lower(primary_tags.team)
```

Then add an **Entities** include `type = SERVICE AND id in ($dt.smartscape.service)` next to the
Data include. For migrating Management Zones and auto-tags to Segments and primary tags, use the
`dt-upgrade` skill.

---

## Discover Primary Tag Keys and Values

Check which values a tag key has before filtering on an exact value:

```dql
timeseries requests = sum(dt.service.request.count, scalar: true),
  by: {primary_tags.environment},
  from: -2h
| sort requests desc
```

A `null` row contains the services without the tag. If values look unexpected (for example a value
that contains a second `key=value` pair, such as `prod;primary_tags.team=checkout`), the tag
source is misconfigured and an exact `==` match misses those services. Use
`startsWith(primary_tags.<key>, "<value>")` as a workaround and report the configuration problem.

---

## Service Name

Use the `dt.service.name` dimension in `by:` — it is available on every `dt.service.*` metric, so
no additional lookup is needed.

A service that was renamed within the query timeframe (for example after service naming rules
changed) shows up as **two rows** with the same `dt.smartscape.service` and different
`dt.service.name` values.

---

## Troubleshooting

| Problem | Cause | Solution |
|---------|-------|----------|
| `smartscapeNodes "SERVICE" \| filter primary_tags.x == ...` is empty | Primary tags are not on SERVICE nodes | Filter a `dt.service.*` metric directly; the `timeseries` result is sufficient |
| Multi-metric `timeseries` returns no or few rows | Default `union: false` intersects the metrics | Add `union: true` |
| Known tagged service is missing | No traffic in timeframe, or it only emits FaaS, messaging, or service mesh metrics | Widen `from:`; query all four inbound metrics with `union: true` |
| Exact tag match misses services | Malformed tag values, or different spelling (`==` is case-sensitive) | Discover the values first (see above); use `matchesValue()` for case-insensitive matching |
| Same service appears twice | Service renamed within the timeframe | Expected: both rows share the same `dt.smartscape.service` |
| `smartscapeNodes "SERVICE" \| filter id in [timeseries …]` misses services | `smartscapeNodes` uses its default timeframe | Set the same `from:` on `smartscapeNodes` and on the sub-query |
