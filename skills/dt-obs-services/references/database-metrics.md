# Outbound Database Query Metrics

Monitor the database queries a service sends: volume, errors, and response time per database.
These metrics are measured on the calling service (client side). For individual statements and
span-level detail, use the `dt-obs-tracing` skill (database spans reference).

**Contents:**

- [Database Load per Service](#database-load-per-service)
- [Slowest Databases](#slowest-databases)
- [Database Errors](#database-errors)
- [Query Rate per Minute](#query-rate-per-minute)
- [Calls to a Monitored Database Entity](#calls-to-a-monitored-database-entity)
- [Database Response Time Degradation](#database-response-time-degradation)

**Key Metrics:**

| Metric Key | Description | Unit |
|------------|-------------|------|
| `dt.service.database.query.count` | Queries sent, failed ones included | count |
| `dt.service.database.query.error_count` | Failed queries | count |
| `dt.service.database.query.response_time` | Query response time (**gauge**) | µs |

**Key Dimensions:** `db.system`, `db.namespace` (database name), `server.address`, `error`
(boolean), and `dt.smartscape.<type>` for the target database entity when Dynatrace monitors it.

Response time is a gauge: use `avg` and `max`. `percentile()` needs `rollup:` on this metric and
then returns a percentile of per-interval averages, not of individual queries. The metrics have
no `endpoint.name`.

`query.error_count` only has data for databases with failed queries. Combine it with other
metrics using `union: true`, otherwise every database without errors is dropped.

### Database Load per Service

```dql
timeseries {
    queries = sum(dt.service.database.query.count, scalar: true),
    errors = sum(dt.service.database.query.error_count, scalar: true),
    avg_rt = avg(dt.service.database.query.response_time, scalar: true)
  }, by: {dt.service.name, db.system, db.namespace}, union: true
| fieldsAdd errors = coalesce(errors, 0)
| fieldsAdd avg_rt_ms = avg_rt / 1000, error_rate_pct = (errors * 100.0) / queries
| sort queries desc
```

#### Query Volume over Time

```dql
timeseries queries = sum(dt.service.database.query.count),
  by: {dt.service.name, db.system, db.namespace}
```

### Slowest Databases

```dql
timeseries {
    queries = sum(dt.service.database.query.count, scalar: true),
    avg_rt = avg(dt.service.database.query.response_time, scalar: true),
    max_rt = max(dt.service.database.query.response_time, scalar: true)
  }, by: {db.system, db.namespace, server.address}
| fieldsAdd avg_rt_ms = avg_rt / 1000, max_rt_ms = max_rt / 1000
| filter queries > 100
| sort avg_rt_ms desc
| limit 20
```

### Database Errors

```dql
timeseries {
    queries = sum(dt.service.database.query.count, scalar: true),
    errors = sum(dt.service.database.query.error_count, scalar: true)
  }, by: {dt.service.name, db.system, db.namespace, server.address}, union: true
| filter isNotNull(errors) and errors > 0
| fieldsAdd error_rate_pct = (errors * 100.0) / queries
| sort errors desc
```

### Query Rate per Minute

```dql
timeseries queries_per_min = sum(dt.service.database.query.count, rate: 1m),
  by: {dt.service.name, db.system, db.namespace}
```

### Calls to a Monitored Database Entity

The target database entity dimension is named after the entity type. Pick the type from the catalog, for
example `dt.smartscape.aws_rds_dbinstance` or `dt.smartscape.db_instance_postgres`:

```dql
timeseries {
    queries = sum(dt.service.database.query.count, scalar: true),
    avg_rt = avg(dt.service.database.query.response_time, scalar: true)
  }, by: {dt.service.name, dt.smartscape.aws_rds_dbinstance}
| filter isNotNull(dt.smartscape.aws_rds_dbinstance)
| fieldsAdd database = getNodeName(dt.smartscape.aws_rds_dbinstance), avg_rt_ms = avg_rt / 1000
| sort queries desc
```

To find which database entity types are present, list the `dt.smartscape.*` dimensions of the metric and exclude `dt.smartscape.service`:

```dql
fieldsSnapshot metrics, by: {metric.key}
| filter metric.key == "dt.service.database.query.count" and startsWith(field, "dt.smartscape.")
| filter field != "dt.smartscape.service"
| fields field, relative_count
```

### Database Response Time Degradation

```dql
timeseries recent = avg(dt.service.database.query.response_time, scalar: true),
  by: {dt.service.name, db.system, db.namespace}, from: now() - 15m
| append [
  timeseries baseline = avg(dt.service.database.query.response_time, scalar: true),
    by: {dt.service.name, db.system, db.namespace}, from: now() - 75m, to: now() - 15m
]
| summarize {recent = takeMax(recent), baseline = takeMax(baseline)},
  by: {dt.service.name, db.system, db.namespace}
| fieldsAdd degradation_pct = (recent - baseline) * 100.0 / baseline
| filter degradation_pct > 50
| sort degradation_pct desc
```

---

**← Back to**: [Application Services Skill](../SKILL.md) · [Service Metrics Catalog](service-metrics-catalog.md)
