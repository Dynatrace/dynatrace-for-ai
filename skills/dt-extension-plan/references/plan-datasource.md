# Plan: datasource extension

Kind-specific rules for a plan whose `### Extension Kind` is `Datasource extension`; the section contract is in [plan](plan.md). The extension owns the collection expression, so it owns every naming, unit and dimension decision (the opposite of [plan-metadata](plan-metadata.md), where all of that arrives fixed).

## Datasource types

| Datasource | Use when | Collection |
|---|---|---|
| Prometheus | `/metrics` or OpenMetrics endpoint | LOCAL or REMOTE |
| JMX | Java app with MBeans | LOCAL only |
| SNMP | Network device with OIDs | REMOTE only |
| PMI | IBM middleware, mainly WebSphere Application Server (PMI counters) | LOCAL only |
| SQL | Oracle/MSSQL/MySQL/HANA/DB2/PostgreSQL/Snowflake | REMOTE only |
| JDBC | Any JDBC database not in the SQL list | REMOTE only |
| WMI | Windows system metrics | LOCAL or REMOTE |
| Python | No declarative datasource fits | LOCAL or REMOTE |

Always prefer a declarative datasource over Python.

`snmptraps` is not a separate plan type: write SNMP. If the signal is trap notifications (logs/events), say so in the `### Datasource` text; the datasource step writes `snmptraps:` per its SNMP reference.

### Collection location

Where the table forces a location, use it; otherwise decide and **state the reason in the plan**:

| Choose | When |
|---|---|
| LOCAL | A OneAgent runs on the host and the technology exposes its data locally |
| REMOTE | Target is network-reachable with no OneAgent: appliances, managed cloud services, containers without OneAgent |
| BOTH | Target can be monitored either way |

REMOTE runs on an ActiveGate carrying the datasource module: record that as a prerequisite, and the expected target count (REMOTE concentrates load). A loopback-bound endpoint (`localhost:9113`) is unreachable from an ActiveGate and forces LOCAL. If genuinely ambiguous, ask.

## Planning from an existing extension

Ask once, before planning: keep the shipped metric model as is, or redesign it to current practice. State the cost of a redesign: a renamed key starts a new series (history, dashboards and alerts on the old key stop matching) and a renamed feature-set id breaks the monitoring configurations already using it. A redesign suits an extension nobody depends on yet, such as a proof of concept or one not yet rolled out.

| Choice | The plan |
|---|---|
| Keep as shipped | Metric keys, feature-set ids, units and dimensions are taken verbatim from the descriptor. A violation of the rules in this file or [plan-metrics](plan-metrics.md) (an illegal key, a unit outside the enum) is not fixed: list it under `### Open Questions` with the rule it breaks |
| Redesign | Apply the rules below as for a new extension. Add one bold line after the final table, `**Key changes from the shipped extension:** old key → new key`, one entry per changed key or feature-set id, so later steps can update the dashboards and alerts that use them |

If the user cannot answer, keep as shipped and record the assumption. In both cases the Source column comes from the descriptor's `value` expressions, and Type evidence reads `declared in extension.yaml, not observed` unless a sample is supplied.

## Metric keys: design them

For a new extension, or a redesign ([above](#planning-from-an-existing-extension)). Dot-delimited, hierarchical, general to specific: `{technology}.{subsystem}.{measurement}`, e.g. `redis_memory_used_bytes` becomes `redis.memory.used`. Convert source names explicitly. Full naming and reserved-pattern rules: [plan-metrics](plan-metrics.md).

- No dimension values (instance, host, database name) in the key.
- No datasource in the key (`jmx.`, `wmi.`, `prometheus.`).
- Plural noun over a `.count` suffix: `redis.connections`, not `redis.connection.count`.
- Prometheus recording-rule colons (`technology:metric_name`) are invalid in keys: map them, and underscores, to dots.
- Name the key for what the metric measures, not the source name. Where test data contradicts the name (a `_total` sampling `0.87`), the key follows the data (`redis.keyspace.hit_ratio`); record the divergence in the Type evidence note.

## Feature sets

`default` is always-on: id literally `default`, at least one metric, `recommended: n/a`, no description, exempt from `featureSetsMetadata`. Every other set is opt-in: short lowercase id (`snake_case` if multiword), display name, `recommended` flag; the datasource step copies these into `featureSetsMetadata`. **An id is a stable contract**: renaming breaks the monitoring configurations already using it. Split a set only when its metrics are genuinely optional (cost, cardinality, licensing, partial relevance); never one set per metric.

## The Source column

The raw expression the datasource uses, not the Dynatrace key:

| Datasource | Source holds |
|---|---|
| Prometheus | exposed metric name (`redis_memory_used_bytes`) |
| SQL / JDBC | result-set column, plus the query if not obvious |
| SNMP | OID (`1.3.6.1.2.1.2.2.1.10`) |
| JMX | MBean attribute (`HeapMemoryUsage.used`) |
| WMI | class property with its class |
| Python | how the value is fetched: endpoint, command, API field path |

## Metrics absent from the test data

Test data does not prune metrics here: a metric in the research report but absent from the sample is still planned; note it as unverified in Type evidence. A research `UNVERIFIED` label covers whether the metric exists, not only its type: carry it into Type evidence as `{metric}: existence unverified` and add an Open Question. Given a bare description rather than a report, and a well-known fixed metric surface (Prometheus `stub_status`, JVM `java.lang:*`), extending beyond the user's list is reasonable if the additions are marked unverified with their origin.

## Histograms

A `histogram` row is one plan row that becomes three ingested series; the base key is never ingested on its own (derived keys, per-bucket policy: [plan-metrics](plan-metrics.md)). Decisions to record when choosing `type: histogram` (full detail: [plan-test-data](plan-test-data.md) Histograms):

- Bucket ingestion is disabled by default; it needs the advanced extension monitoring configuration.
- DQL `timeseries percentile` requires DPS with the Metrics powered by Grail rate card: raise it when confirming the deployment target.

**Python caveat:** `self.report_metric()` reports a gauge unless given a `metric_type=`. A `count` needs `MetricType.COUNT` or `MetricType.DELTA` at the call site, a `histogram` needs a `SummaryStat` value, and a cumulative `count` needs the extension to track the previous value between polls. State this in the plan; without the flag it ships as a gauge and nothing fails.

Type determination per datasource: [plan-test-data](plan-test-data.md) Metric types, plus the datasource references of `dt-extension-development` (`datasource-prometheus`, `datasource-snmp`, `datasource-wmi`, `datasource-jmx`, `datasource-pmi`, `datasource-sql`, `datasource-python`).
