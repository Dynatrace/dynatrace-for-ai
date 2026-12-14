# Metrics in the collector

Prometheus, host metrics, StatsD, span metrics, delta temporality and histogram handling; prerequisite: [otel](../otel.md). Unit, histogram-suffix and key rules shared across the extension live in [metrics](../metrics.md); this file is the collector mechanics.

## Delta temporality is mandatory

Dynatrace requires delta; cumulative data is accepted and wrong (the costliest silent mistake). Prometheus, most SDK defaults, `host_metrics` counters, `kubelet_stats` and `k8s_cluster` produce cumulative sums and need conversion before export.

```yaml
processors:
  cumulative_to_delta:
    max_staleness: 25h
```

- `max_staleness` must be well above the collection interval; if it expires between scrapes the baseline is lost and the point dropped. `25h` is the Dynatrace convention.
- Put it last in the processor list; aggregating after converting yields deltas that no longer match their series.
- Convert at exactly one point (it is stateful). In agent-to-gateway chains keep agents cumulative and convert on the single outbound gateway; if that gateway is replicated, route by series with the `load_balancing` exporter (`routing_key: resource` or `streamID`; see [traces](traces.md)).

## Prometheus

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: node-exporter
          scrape_interval: 60s
          static_configs:
            - targets: ["prometheus-node-exporter:9100"]
processors:
  metric_start_time:
  cumulative_to_delta: {max_staleness: 25h}
service:
  pipelines:
    metrics: {receivers: [prometheus], processors: [metric_start_time, cumulative_to_delta], exporters: [otlp_http]}
```

- `metric_start_time` goes before `cumulative_to_delta`: scrapes carry no start timestamp, so otherwise the first delta of every series is discarded.
- A single collector scraping many targets becomes the bottleneck; shard with the target allocator ([kubernetes](kubernetes.md)).
- Labels become dimensions and cost scales with series count. Drop high-cardinality labels (`pod`, `instance`, `container_id`, `le` on non-histogram series) at the collector with `transform` or `filter` ([data-handling](data-handling.md)).

## Histograms

The `prometheus` receiver collapses each histogram family (`_bucket`, `_sum`, `_count`, `le`) into one OTLP Histogram point, and Dynatrace does not split it into metric keys on ingest. Produce them in the collector:

| Prometheus part | Exported key | Meaning |
|---|---|---|
| `_count` | `{base}_count` | Observation count |
| `_sum` | `{base}_sum.count` | Running sum as a count-type metric |
| `_bucket{le}` | `{base}_bucket.count` (`le` dimension) | Per-bucket counts |

`{base}` is the plan's `Metric key` verbatim (a plan records a `histogram` under its base name without suffix; one plan row becomes these keys). These suffixes are the only sanctioned key derivation, and only for rows the plan types `histogram`. A scraped name that differs from the plan key is an ingest-side rename the plan must record; do it once, explicitly, before extraction.

```yaml
processors:
  transform/histogram:
    error_mode: ignore
    metric_statements:
      - context: metric
        statements:
          - extract_count_metric(true) where type == METRIC_DATA_TYPE_HISTOGRAM
          - extract_sum_metric(true) where type == METRIC_DATA_TYPE_HISTOGRAM
          - replace_pattern(name, "_sum$", "_sum.count") where IsMatch(name, ".*_sum$")
  filter/histogram:
    error_mode: ignore
    metrics: {metric: [type == METRIC_DATA_TYPE_HISTOGRAM]}
service:
  pipelines:
    metrics: {receivers: [prometheus], processors: [metric_start_time, transform/histogram, filter/histogram, cumulative_to_delta], exporters: [otlp_http]}
```

- Order: `transform/histogram` before `filter/histogram` (else histograms are dropped before extraction), both after `metric_start_time` and before `cumulative_to_delta`. The same pattern works for an `otlp` source (no `metric_start_time`).
- `replace_pattern` is anchored on the suffix so the base name never changes.
- The boolean in `extract_*_metric` sets monotonicity: `true` for monotonic sources, `false` for values that can decrease (e.g. latency sums from sampled spans).
- `_count` and `_sum.count` are counts, so `cumulative_to_delta` still applies.

Buckets, two options (state which you chose when handing back; it decides whether bucket data is queryable):

- Omit `filter/histogram`: the OTLP Histogram is stored and queryable with DQL `timeseries percentile`; no `_bucket.count` keys or `le` dimension are created. Percentiles need DPS with the Metrics powered by Grail rate card and bucket ingestion is off by default, so a bucket-derived percentile may resolve to nothing until enabled (see [metrics](../metrics.md)).
- Rename buckets that arrive as separate metrics (receiver did not recognise the family): `replace_pattern(name, "_bucket$", "_bucket.count") where IsMatch(name, ".*_bucket$")`. This yields `{base}_bucket.count` with `le` as a dimension, as the Dynatrace Prometheus extension does.

## Host metrics

Every scraper and most metrics are toggleable and the default set is broad. Use multiple named receivers at different intervals and `resource_detection` for host identity:

```yaml
receivers:
  host_metrics/1m:
    collection_interval: 60s
    scrapers:
      cpu:
        metrics: {system.cpu.utilization: {enabled: true}, system.cpu.time: {enabled: false}}
      memory:
        metrics: {system.memory.utilization: {enabled: true}}
  host_metrics/1h:
    collection_interval: 1h
    scrapers:
      system:
        metrics: {system.uptime: {enabled: true}}
processors:
  resource_detection:
    detectors: ["system"]
    system:
      resource_attributes: {host.name: {enabled: true}, host.id: {enabled: true}, host.arch: {enabled: true}, os.type: {enabled: true}}
  cumulative_to_delta: {max_staleness: 25h}
service:
  pipelines:
    metrics: {receivers: [host_metrics/1m, host_metrics/1h], processors: [resource_detection, cumulative_to_delta], exporters: [otlp_http]}
```

- `host.ip` is detected as an array, and array-valued resource attributes cause the metric to be dropped; flatten with `set(resource.attributes["host.ip"], resource.attributes["host.ip"][0])`.
- The `process` scraper emits a series per process (cardinality blowup): filter insignificant processes (e.g. resident memory under 1 MiB) and delete unneeded process attributes.
- Be explicit with `enabled: false` for unwanted metrics; an upstream default flip adds them silently after an upgrade. A misspelled metric name under `scrapers` is accepted and collects nothing.

## Metrics from spans

`span_metrics` is a connector: exporter on a traces pipeline, receiver on a metrics pipeline. Emit delta directly so no `cumulative_to_delta` is needed:

```yaml
connectors:
  span_metrics:
    aggregation_temporality: AGGREGATION_TEMPORALITY_DELTA
    namespace: requests
    metrics_flush_interval: 15s
service:
  pipelines:
    traces:              {receivers: [otlp], exporters: [otlp_http]}
    traces/span_metrics: {receivers: [otlp], exporters: [span_metrics]}
    metrics:             {receivers: [span_metrics], exporters: [otlp_http]}  # add transform/histogram + filter/histogram if buckets unneeded
```

Feed it unsampled spans (separate branch as above); fed from a sampled pipeline, derived counts describe the sample, not real traffic.

## StatsD and Kafka

```yaml
receivers:
  statsd:
    endpoint: 0.0.0.0:8125
    aggregation_interval: 60s      # flush cadence; keeps volume sane
    timer_histogram_mapping:
      - {statsd_type: histogram, observer_type: histogram, histogram: {max_size: 100}}
      - {statsd_type: timing, observer_type: histogram, histogram: {max_size: 100}}
```

`kafka_metrics` monitors a Kafka cluster (broker, topic, consumer group); the `kafka` receiver instead consumes telemetry buffered through Kafka ([data-handling](data-handling.md)).

