# Service Metrics Catalog

Definitions of the built-in `dt.service.*` metrics: type, unit, meaning, and the dimensions each
metric can be split by. Read this before writing a `timeseries` query on a `dt.service.*` metric.
Splitting by a dimension a metric does not have returns `null` for that dimension, not an error.

## Contents

- [Metrics](#metrics)
- [Rules That Follow From the Definitions](#rules-that-follow-from-the-definitions)
- [Dimensions](#dimensions)

---

## Metrics

| Metric | Type | Unit | Meaning |
|--------|------|------|---------|
| `dt.service.request.response_time` | histogram | µs | Server-side response time of requests a service receives. Excludes proxy and network time and any asynchronous work after the response is sent. |
| `dt.service.request.count` | counter | count | Requests a service receives, failed ones included. |
| `dt.service.request.failure_count` | counter | count | Failed requests a service receives. |
| `dt.service.request.service_mesh.response_time` | histogram | µs | Response time measured at the service mesh ingress. |
| `dt.service.request.service_mesh.count` | counter | count | Requests received through the service mesh. |
| `dt.service.request.service_mesh.failure_count` | counter | count | Failed requests received through the service mesh. |
| `dt.service.messaging.publish.count` | counter | count | Messages a service publishes to queues or topics. |
| `dt.service.messaging.receive.count` | counter | count | Messages a service receives from queues or topics. |
| `dt.service.messaging.process.count` | counter | count | Messages a service processes, **failed ones included**. |
| `dt.service.messaging.process.failure_count` | counter | count | Messages whose processing failed. |
| `dt.service.messaging.process.duration` | histogram | µs | Time spent processing a message. |
| `dt.service.faas_invoke.count` | counter | count | Function as a Service (FaaS) invocations, failed ones included. |
| `dt.service.faas_invoke.duration` | histogram | µs | Duration of FaaS invocations. |
| `dt.service.faas_invoke.failure_count` | counter | count | Failed FaaS invocations. |
| `dt.service.database.query.count` | counter | count | Outbound queries a service sends to a database, failed ones included. |
| `dt.service.database.query.response_time` | **gauge** | µs | Response time of outbound database queries. |
| `dt.service.database.query.error_count` | counter | count | Outbound database queries that failed: the client span has an error status, a recorded exception, or `error.type`. |

---

## Rules That Follow From the Definitions

- **Histogram vs gauge.** `percentile()` and `median()` work directly on histograms. On the gauge
  `dt.service.database.query.response_time` they need `rollup:` and then return a percentile of
  per-interval averages, not of individual queries. Use `avg` and `max` for database response time.
- **Units.** All response time and duration metrics are in microseconds. Divide by 1000 for ms.
- **Counts include failures.** `request.count`, `messaging.process.count`, `faas_invoke.count`, and
  `database.query.count` all include failed items. Failure rate = `failure_count / count`, never
  `failure_count / (count + failure_count)`.
- **The failure flag differs by metric.** `failed` (boolean) exists on the count and duration
  metrics of requests, service mesh, message processing, and FaaS, but not on their
  `failure_count`. The database metrics use `error` (boolean) instead, on `count` and
  `response_time` only. Splitting response time by `failed` or `error` separates slow failures
  from slow successes.
- **Combining metrics needs `union: true`.** By default a `timeseries` with several aggregations
  only returns rows where every aggregation has data for the same dimension values, like an
  inner join. This holds even for two aggregations of the same metric with different `filter:`
  values. The `failure_count` and `error_count` metrics for messaging, FaaS, and databases only
  have data once something fails, and publishers, consumers, functions, and mesh ingresses are
  often different services. Without `union: true` such rows silently drop out, and an
  error-free timeframe returns nothing. With `union: true` every row is kept and a missing
  metric is `null`; wrap it in `coalesce(<field>, 0)` before calculating rates. Alternatively,
  split the count metric by its `failed` or `error` dimension. Use `union: true` for every
  combination of metrics. `dt.service.request.failure_count` usually also reports zeros for
  services without failures, so request-metric combinations tend to keep their rows without it,
  but do not rely on that.
- **FaaS invocations are also requests.** Every FaaS invocation is also counted in
  `dt.service.request.count`, whatever its trigger. Do not add the two. Use `faas_invoke.*` for
  the cold start and trigger split.
- **No host dimension for the measured service.** No `dt.service.*` metric has `host.name`, and
  none has the measured service's host. The database metrics can have `dt.smartscape.host`, but
  that is the database's host (see [Database metrics](#database-metrics)). To split a service
  by host, use spans or the Smartscape topology.

---

## Dimensions

### Shared dimensions

All metrics above, except the database metrics, share this set:

| Group | Dimensions |
|-------|------------|
| Service | `dt.service.name`, `dt.smartscape.service`, `service.name`, `service.namespace` |
| Process | `dt.process_group.id`, `dt.process_group.detected_name`, `dt.host_group.id`, `dt.agent.module.type` |
| Kubernetes | `k8s.cluster.name`, `k8s.cluster.uid`, `k8s.namespace.name`, `k8s.workload.kind`, `k8s.workload.name`, `k8s.namespace.label.<name>`, `k8s.namespace.annotation.<name>` |
| Cloud | `aws.account.id`, `aws.region`, `azure.location`, `azure.resource.group`, `azure.subscription`, `gcp.project.id`, `gcp.region` |
| Release | `deployment.release_product`, `deployment.release_stage`, `deployment.release_version` |
| Ownership | `dt.cost.costcenter`, `dt.cost.product`, `primary_tags.<key>`, `dt.security_context` |
| Technology | `rpc.system`, `telemetry.sdk.language`, `telemetry.sdk.name` |
| Pipeline | `dt.system.monitoring_source`, `dt.openpipeline.pipelines` |
| Classic entities | `dt.entity.service`, `dt.entity.process_group`, `dt.entity.kubernetes_cluster`, `dt.entity.cloud_application`, `dt.entity.cloud_application_namespace` |

Prefer `dt.service.name` or `dt.smartscape.service` over the deprecated `dt.entity.*` dimensions.
Tenants can also expose Smartscape dimensions that are not in the definitions, such as
`dt.smartscape.k8s_cluster` or `dt.smartscape.service_deployment`. Check with `fieldsSnapshot`
(see `dt-dql-essentials`, discovery reference) before relying on them.

### Additional dimensions per metric

| Metric | Additional dimensions |
|--------|-----------------------|
| `request.response_time` | `endpoint.name`, `http.request.method`, `failed` |
| `request.count` | `endpoint.name`, `http.request.method`, `http.response.status_code`, `rpc.grpc.status_code`, `failed` |
| `request.failure_count` | `endpoint.name`, `http.request.method`, `http.response.status_code`, `rpc.grpc.status_code` |
| `service_mesh.response_time` | `http.request.method`, `failed` |
| `service_mesh.count` | `http.request.method`, `http.response.status_code`, `rpc.grpc.status_code`, `failed` |
| `service_mesh.failure_count` | `http.request.method`, `http.response.status_code`, `rpc.grpc.status_code` |
| `messaging.publish.count` | `messaging.system`, `messaging.destination.name`, `server.address`, `server.port`, `server.resolved_ips` |
| `messaging.receive.count` | `messaging.system`, `messaging.destination.name` |
| `messaging.process.count` | `messaging.system`, `messaging.destination.name`, `failed` |
| `messaging.process.failure_count` | `messaging.system`, `messaging.destination.name` |
| `messaging.process.duration` | `messaging.system`, `messaging.destination.name`, `failed` |
| `faas_invoke.count`, `faas_invoke.duration` | `cloud.provider`, `faas.trigger`, `faas.coldstart`, `failed` |
| `faas_invoke.failure_count` | `cloud.provider`, `faas.trigger`, `faas.coldstart` |

Gaps to remember: the response time metrics have no `http.response.status_code`, and the service
mesh metrics have no `endpoint.name`.

### Database metrics

The `dt.service.database.query.*` metrics use a smaller base set. They keep the service, process,
cloud, release, ownership, and `telemetry.sdk.*` dimensions, and from the Kubernetes group only
`k8s.cluster.name`, `k8s.cluster.uid`, `k8s.namespace.name`, `k8s.workload.kind`, and
`k8s.workload.name`. They have no `endpoint.name`, no `dt.entity.*`, and no `rpc.system`. To tie
database load to the endpoint that caused it, use spans (`dt-obs-tracing`, database spans
reference).

Additional dimensions:

| Dimension | Meaning |
|-----------|---------|
| `db.system` | Database technology, e.g. `postgresql`, `mysql`, `mssql`, `redis`, `dynamodb`. On spans the field is `db.system.name` or `db.system`. |
| `db.namespace` | Database name. Empty for systems without one, e.g. Redis or DynamoDB. |
| `server.address`, `server.port` | Database endpoint as the client sees it. |
| `server.resolved_ips` | Resolved IP addresses (string array). |
| `error` | `true` for failed queries. On `count` and `response_time` only. |
| `dt.smartscape.<type>` | The target database entity, if Dynatrace monitors it. One dimension per entity type, e.g. `dt.smartscape.db_instance_postgres`, `dt.smartscape.db_database_postgres`, `dt.smartscape.aws_rds_dbinstance`, `dt.smartscape.aws_rds_dbcluster`, `dt.smartscape.aws_elasticache_cachecluster`, `dt.smartscape.azure_microsoft_sql_servers`, `dt.smartscape.azure_microsoft_cache_redis`, and `dt.smartscape.host` or `dt.smartscape.process` for the host or process the database runs on. Absent when the database is not monitored. |

The `dt.smartscape.host` on a database metric is the **database's** host, not the calling
service's host.

### Value sets

| Dimension | Values |
|-----------|--------|
| `faas.trigger` | `http`, `pubsub`, `datasource`, `timer`, `other` (OpenTelemetry well-known values) |
| `faas.coldstart` | boolean; `true` for the first invocation of a new function instance |
| `cloud.provider` | e.g. `aws`, `azure`, `gcp` |
| `failed`, `error` | boolean |

---

**← Back to**: [Application Services Skill](../SKILL.md) · [Service Metrics Reference](service-metrics.md)
