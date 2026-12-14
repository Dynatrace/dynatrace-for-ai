# Prometheus Datasource

Prometheus datasource syntax: scraping a Prometheus-format `/metrics` endpoint, from an ActiveGate (remote) or from the host by OneAgent (local). The plan's collection location decides which. Requires the plan's datasource type Prometheus and the flow in [datasource](datasource.md).

Schema: `prometheus.schema.json`. Limits: 10 groups, 10 subgroups per group, 100 metrics and 25 dimensions per group/subgroup. The scrape endpoint URL belongs in the activation configuration, set by the operator.

## Structure

`prometheus:` is an array of groups; groups may nest `subgroups`.

```yaml
prometheus:
  - group: "HTTP Server"
    interval:
      minutes: 1
    dimensions:
      - key: handler
        value: label:handler
    droppedDimensions:
      - le
      - quantile
    metrics:
      - key: my.extension.http.requests          # source `_total` dropped: the key names what is measured
        value: metric:http_requests_total
        type: count
    subgroups:
      - subgroup: "Go Runtime"
        featureSet: advanced
        metrics:
          - key: my.extension.go.goroutines
            value: metric:go_goroutines
            type: gauge
```

## Prefixes

`value` always carries a prefix: `metric:{name}` for metrics, `label:{name}` for labels. The schema types it as a plain string; a bare name validates and silently collects nothing. Non-label dimensions use `const:` and `var:`.

A label needs a `dimensions` entry only to be renamed or filtered; unreferenced labels are ingested under their own names.

`queryMetrics: [{key: my.extension.jvm}]` ingests every metric under a key prefix, but keys then carry source artifacts (`_total`, `_seconds`) and cannot satisfy [metrics](metrics.md), Keys. Prefer explicit `metrics`.

## droppedDimensions

Excludes labels from ingestion (high-cardinality `le`, `quantile`, `pod`). Valid on group, subgroup, or metric.

## Types

| Prometheus type | Dynatrace `type` |
|---|---|
| counter | `count` (never write `counter`) |
| gauge | `gauge` |
| histogram | `histogram` |
| summary | `histogram` |

## Histograms and summaries

With `type: histogram`, `value` is the base name with no `_bucket`, `_sum` or `_count` suffix:

```yaml
metrics:
  - key: my.extension.http.response.time
    value: metric:http_response_time_seconds
    type: histogram
```

Dynatrace derives `{key}_count`, `{key}_sum.count` and `{key}_bucket.count` (split by `le`; by `quantile` for a summary). The base key is not ingested or queryable; its metadata is written against the derived keys, and it appears only here. Details, units and bucket-ingestion caveats: [metrics](metrics.md), Histograms.

- Do not drop `le` (or `quantile`) on a `type: histogram` metric; do drop it on explicit `_sum`/`_count` count metrics.
- Do not declare `_bucket` series as `gauge`: one series per `le` with no percentile semantics.
- Without a need for percentiles, declare `_sum` and `_count` as explicit `count` metrics and skip `histogram`.

## Feature sets

Valid on group, subgroup and metric; set at the highest level that is true. The default set is expressed by omitting `featureSet` (never `featureSet: default`); see [datasource](datasource.md), Feature sets.
