# FaaS Invocation Metrics

Monitor Function as a Service invocations (for example AWS Lambda, Azure Functions, Google Cloud
Functions): volume, failures, duration, cold starts, and trigger types.

**Key Metrics:**

| Metric Key | Description | Unit |
|------------|-------------|------|
| `dt.service.faas_invoke.count` | Invocations, failed ones included | count |
| `dt.service.faas_invoke.failure_count` | Failed invocations | count |
| `dt.service.faas_invoke.duration` | Invocation duration (histogram) | µs |

**Key Dimensions:** `faas.trigger` (`http`, `pubsub`, `datasource`, `timer`, `other`),
`faas.coldstart` (boolean), `cloud.provider`, `failed`.

Every invocation is also counted in `dt.service.request.count`, so the request metrics in
[service-metrics.md](service-metrics.md) already include functions. Use the FaaS metrics for the cold start and trigger split, and never
add them to the request metrics.

`faas_invoke.failure_count` only has data for functions that failed. Combine it with other
metrics using `union: true`, otherwise every function without failures is dropped.

### Invocation Health

```dql
timeseries {
    invocations = sum(dt.service.faas_invoke.count, scalar: true),
    failures = sum(dt.service.faas_invoke.failure_count, scalar: true),
    p95 = percentile(dt.service.faas_invoke.duration, 95, scalar: true)
  }, by: {dt.service.name, cloud.provider}, union: true
| fieldsAdd failures = coalesce(failures, 0)
| fieldsAdd p95_ms = p95 / 1000, failure_rate_pct = (failures * 100.0) / invocations
| sort failures desc
```

### Cold Start Rate

```dql
timeseries invocations = sum(dt.service.faas_invoke.count, scalar: true),
  by: {dt.service.name, faas.coldstart}
| summarize {
    total = sum(invocations),
    cold = sum(if(faas.coldstart == true, invocations, else: 0))
  }, by: {dt.service.name}
| fieldsAdd cold_start_pct = (cold * 100.0) / total
| sort cold_start_pct desc
```

### Cold Start Duration Penalty

```dql
timeseries {
    invocations = sum(dt.service.faas_invoke.count, scalar: true),
    p50 = percentile(dt.service.faas_invoke.duration, 50, scalar: true),
    p95 = percentile(dt.service.faas_invoke.duration, 95, scalar: true)
  }, by: {dt.service.name, faas.coldstart}
| fieldsAdd p50_ms = p50 / 1000, p95_ms = p95 / 1000
| sort dt.service.name, faas.coldstart
```

### Invocations by Trigger Type

```dql
timeseries {
    invocations = sum(dt.service.faas_invoke.count, scalar: true),
    failures = sum(dt.service.faas_invoke.failure_count, scalar: true)
  }, by: {dt.service.name, faas.trigger}, union: true
| fieldsAdd failures = coalesce(failures, 0)
| fieldsAdd failure_rate_pct = (failures * 100.0) / invocations
| sort invocations desc
```

### Slow Failures vs Slow Successes

```dql
timeseries p95 = percentile(dt.service.faas_invoke.duration, 95, scalar: true),
  by: {dt.service.name, failed}
| fieldsAdd p95_ms = p95 / 1000
| sort dt.service.name, failed
```

---

**← Back to**: [Application Services Skill](../SKILL.md) · [Service Metrics Catalog](service-metrics-catalog.md)
