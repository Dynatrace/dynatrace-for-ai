# Plan: test data

How to read sample data (captured output from the monitored technology) while writing the plan ([plan](plan.md)). Optional, but when present it is authoritative for **metric types, units and dimension names**: where it disagrees with the research report, the test data wins. For a datasource extension it does not prune metrics (unsampled documented metrics are still planned, marked unverified); for a metadata extension the ingest is authoritative for existence too ([plan-metadata](plan-metadata.md)).

## Identify the format first

No required format. Work out what you have before extracting.

| Looks like | Format | Type signal |
|---|---|---|
| `# TYPE x counter` / `name{label="v"} 1.0` | Prometheus text | explicit `# TYPE` |
| `.1.3.6.1.2.1.2.2.1.10.1 = Counter64: 8823` | `snmpwalk` | SNMP syntax token |
| `{...}` / `[...]` | JSON API response | none: infer from naming and repeated samples |
| Header row + rows | SQL/CSV result | none: infer |
| `java.lang:type=GarbageCollector,...` + attributes | JMX MBean dump | attribute name semantics |
| `PerfRawData_*` / `PerfFormattedData_*` | WMI | class-name prefix |
| `receivers:` / `processors:` / `exporters:` / `service.pipelines` | OTel Collector config | none: declares what is collected, not what values look like |
| `resourceMetrics` / `scopeMetrics` with `gauge`/`sum`/`histogram` | OTLP payload (JSON) | data-point kind plus an explicit `unit` |

The two OTel shapes complement each other: config says which metrics exist and from what component (`Ingest source`, existence); payload says kind, unit and attribute keys. An unrecognized format is still worth reading for the three signals.

## Metric types

Valid: `gauge`, `count`, `histogram` (`gauge_statcounter` also for JMX and PMI). Never `counter` (Prometheus term): normalize it. First applicable rule wins:

**1. Explicit declaration**

| Source | Declaration | Type |
|---|---|---|
| Prometheus | `# TYPE x counter` / `gauge` | `count` / `gauge` |
| Prometheus | `# TYPE x histogram` / `summary` | see Histograms |
| SNMP | `Counter32`, `Counter64` | `count` |
| SNMP | `Gauge32`, `Integer`, `TimeTicks` | `gauge` |
| WMI | `PerfRawData_*` / `PerfFormattedData_*` | `count` / `gauge` |
| OTLP | `gauge` / `sum` | `gauge` / `count` |
| OTLP | `histogram` / `exponentialHistogram` | see Histograms |

For an OTLP `sum`, record `isMonotonic` and `aggregationTemporality` alongside the type rather than reasoning from them (non-monotonic sums and delta temporality change what the series means).

**2. Monotonicity across two or more captures:** only rises (or resets to 0) is `count`; rises and falls is `gauge`. The only reliable signal for JSON and SQL. When one capture is ambiguous, ask for a second a minute later.

**3. Naming (last resort):** `_total`, `_count`, `_sum`, `CollectionCount`, `BytesReceived`, `*Errors` give `count`; everything else `gauge`. Every type decided here is an assumption named in Type evidence. Naming is misleading in the wild (counters without `_total`, gauges with it); rule 1 always outranks rule 3.

Per-datasource type rules: see the datasource references of `dt-extension-development` (`datasource-prometheus`, `datasource-snmp`, `datasource-wmi`, `datasource-jmx`, `datasource-pmi`, `datasource-sql`). OTLP has no datasource reference: use the OTLP rows above. Python: `self.report_metric()` reports a gauge, so a `count`/`histogram` needs explicit handling in extension code ([plan-datasource](plan-datasource.md)).

## Histograms and summaries

Bucket structure is invisible in a research report but visible in a scrape: `# TYPE x histogram` followed by `x_bucket{le="..."}` plus `x_sum`, `x_count` (a summary splits on `quantile` instead of `le`). In OTLP: `histogram`/`exponentialHistogram` with `bucketCounts`/`explicitBounds`, or scale and offset. Derived names and the downstream contract: [plan-metrics](plan-metrics.md).

Everything here describes the Prometheus datasource. For a metadata extension none of these decisions is the extension's, and OTLP derived names are unverified ([plan-metadata](plan-metadata.md)).

*Datasource extensions: decide explicitly and record in the plan.*

- **`type: histogram` on the base name** when the distribution matters (latency SLOs, p95). The `value` is the base name, never `_bucket`/`_sum`/`_count`. State: bucket ingestion is disabled by default (advanced extension monitoring configuration); DQL `timeseries percentile` requires DPS with the Metrics powered by Grail rate card.
  ```yaml
  - key: my.extension.http.response.time
    value: http_response_time_seconds   # base name, no suffix
    type: histogram
  ```
- **`type: count` on `x_sum` and `x_count` as separate explicit metrics** when only total and observation count are wanted: cheaper, no bucket cardinality, no rate-card dependency. The right default when nobody asked for percentiles.
- **Never `type: gauge` on `x_bucket` series**: one series per `le`, no percentile semantics, high cardinality.
- `*.hist`/`*.histogram` keys are reserved for `metric.type=histogram`; never on a gauge or count.
- **Bucket cardinality:** count distinct `le` values and record it. It drives `droppedDimensions`: drop `le` and `quantile` for aggregate-only, keep when deliberately ingesting buckets.

## Units

Value ranges resolve the commonest unit bug. Unit values: [plan-metrics](plan-metrics.md).

- **A ratio is not a percent.** A value sampled `0.87` cannot carry `Percent` (expects 0-100). Pick a ratio unit or plan the x100 conversion in the datasource expression, and say which.
- Suffixes pin the unit: `_seconds` is `Second`, `_milliseconds` is `MilliSecond`, `_bytes` is `Byte`, `_ratio` a ratio unit.
- Magnitude betrays: `1.7e9` under a suffixless name is likelier nanoseconds or bytes than whatever the report assumed.
- **OTLP declares a unit**: a free-form UCUM-style string (`By`, `s`, `1`, `%`), a better signal than a suffix but still to be mapped onto the closed Dynatrace enum and checked against magnitude. For a metadata extension it labels and makes `Threshold` interpretable; nothing writes it to `extension.yaml`.

## Dimensions

Take observed label/tag/column keys **verbatim, including casing and dots** (`instance_name` is not `instanceName`; `k8s.pod.name` keeps its dots); a mismatch collects nothing silently.

- **Resource-level attributes count.** OTLP identifying attributes usually sit on `resource`, not data points; data points with no `attributes` is the common shape. Read `resource.attributes` and data-point attributes, recording which level each came from (resource attributes are one config change from vanishing; say so if an entity keys on one). Prefer observed payload over ingest config where they disagree.
- **A collective label list is not a per-metric mapping.** "Labels present: queue, vhost, node" does not say which metric carries which. Do not attach all to every row; record the assignment as inferred (Type evidence or bold note) and treat relationships built on it as contingent until a real sample confirms it.
- Record labels present on only some series: they cannot be always-present id dimensions.
- High-cardinality labels (`uuid`, `id`, `le`, `quantile`, full paths): list on the table's `**High-cardinality dimensions:**` line (the datasource step turns it into `droppedDimensions`) or promote to the entity id dimension. Do not list `le` for a `histogram` row. A metadata extension can only promote to an entity id or filter in the ingest configuration (recorded as a prerequisite with an owner).
- Test data also confirms whether a candidate entity id appears on every series.

## Recording evidence

Every metric table carries a Type evidence note ([plan](plan.md)):

```markdown
**Type evidence:** derived from `redis-sample.prom` (`# TYPE` lines). No evidence for `redis.replication.lag` — assumed `gauge`.
```

Silence is not acceptable: a wrong type ships a metric Dynatrace delta-encodes when it should not, reports as an ever-climbing counter, or flattens and loses bucket structure.
