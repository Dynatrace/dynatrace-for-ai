# Transforming, masking and shipping data

OTTL, filtering, masking/redaction, batching, resilience, multiple backends, inbound auth and collector self-monitoring; prerequisite: the anatomy in [otel](../otel.md).

## OTTL and the transform processor

Contexts: `resource` (host/pod/service identity), `scope`, `span`, `spanevent`, `metric` (rename, unit, type, aggregation), `datapoint` (per-point attributes/values), `log` (body, severity, attributes). Statements are grouped per context under `trace_statements`, `metric_statements`, `log_statements`; they run in order and a later `set` overwrites an earlier one.

```yaml
processors:
  transform:
    error_mode: ignore
    metric_statements: &shared
      - context: resource
        statements: [set(attributes["deployment.environment"], "production")]
      - context: datapoint
        statements: [delete_key(attributes, "container_id")]
    log_statements: *shared
```

`error_mode`: `ignore` (log and continue; use in production), `silent` (continue without logging), `propagate` (default; one nil attribute fails and drops the whole batch). Guard statements with `where` (`... where IsString(attributes["k8s.job.name"])`). Use a YAML anchor to share statement lists across signals.

## Dropping data with filter

Conditions are OR'd and name what to remove (opposite polarity of `redaction.allowed_keys`; mixing them up is the commonest mistake).

```yaml
processors:
  filter:
    error_mode: ignore
    metrics:
      metric: [type == METRIC_DATA_TYPE_HISTOGRAM, 'IsMatch(name, "^k8s\\.volume\\..*")']
      datapoint: ['metric.name == "system.cpu.utilization" and attributes["state"] == "idle"']
    logs: {log_record: [severity_number < SEVERITY_NUMBER_WARN]}
    traces: {span: ['attributes["http.route"] == "/health"']}
```

Dropping at the collector is the cheapest volume reduction. `attributes` and `resource` processors cover plain add/update/delete. Enrich before filtering: a `filter` on `k8s.*` placed before `k8s_attributes` matches nothing.

## Masking and redaction

Mask before export, as early as possible; once data reaches Dynatrace it has left your boundary.

`transform` pattern replacement keeps surrounding text. `$$1` is an escaped capture reference (`$` is the substitution character; a single `$` is eaten):

```yaml
processors:
  transform/masking:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "(^|[\\s\"'])4(\\s*[0-9]){8,14}\\s*(([0-9]\\s*?){4})($|[\\s\"'])", "$$1**** $$3$$5")
    trace_statements:
      - context: span
        statements:
          - replace_all_patterns(attributes, "value", "^4(\\s*[0-9]){8,14}\\s*(([0-9]\\s*){4})$", "**** $$2")
          - set(attributes["user.email"], "****")
```

`replace_pattern` targets one field; `replace_all_patterns(attributes, "value", ...)` sweeps all attribute values; overwrite whole attributes with `set`. Blanking `client.address` also removes legitimate server-to-server topology detail.

`redaction` is an allow-list (fails closed) but does not reach free-text log bodies; combine with `transform` for those. An incomplete `allowed_keys` silently strips attributes needed downstream (`k8s.*`, `service.name`):

```yaml
processors:
  redaction:
    allow_all_keys: false          # everything not allowed or ignored is removed
    allowed_keys: [description, name, k8s.namespace.name, k8s.deployment.name]   # kept; values checked against blocked_values
    ignored_keys: [service.name]   # kept, not value-checked
    blocked_values: ["4[0-9]{12}(?:[0-9]{3})?", "^[\\w\\.]+@([\\w-]+\\.)+[\\w-]{2,4}$"]   # regexes (Visa, email); matches are masked
    summary: info                  # adds attributes recording what was redacted
```

## Batching

Prefer queue-level batching on the exporter:

```yaml
exporters:
  otlp_http:
    sending_queue: {enabled: true, num_consumers: 10, queue_size: 5000, batch: {min_size: 1000, max_size: 2000, flush_timeout: 30s}}
```

`flush_timeout` bounds latency when traffic is thin. The `batch` processor (`send_batch_size: 1000`, `send_batch_max_size: 2000`, `timeout: 10s`) still works; put it last (batching before filtering builds batches that are partly discarded).

## Resilience

```yaml
extensions:
  file_storage: {directory: /var/lib/otelcol/file_storage, create_directory: true, fsync: true,
     compaction: {on_start: true, on_rebound: true, check_interval: 5s}}
processors:
  memory_limiter: {check_interval: 1s, limit_mib: 1024, spike_limit_mib: 256}
exporters:
  otlp_http:
    sending_queue: {enabled: true, num_consumers: 10, queue_size: 5000, storage: file_storage}
    retry_on_failure: {enabled: true, initial_interval: 5s, max_interval: 30s, max_elapsed_time: 300s}
```

- `memory_limiter` goes first in every pipeline: it refuses data under pressure instead of the process being OOM-killed (placed later, earlier stages already allocated).
- `sending_queue.storage` persists the queue across restarts; in-memory items are lost on a crash.
- `retry_on_failure.max_elapsed_time` bounds retries before data is dropped.
- One `file_storage` extension can also back `file_log` offsets ([logs](logs.md)).
- Kafka as a long buffer: exporter `kafka` with empty `traces:`, `metrics:`, `logs:` keys (they enable each signal with default topics; they look wrong but are correct), consumed by a second collector with the `kafka` receiver.

## Multiple backends

List several exporters (for example `otlp_http` and `otlp_grpc/secondary`); they receive independently, so one failing does not block another. When destinations need different processing, split after shared work with the `forward` connector so common processors run once:

```yaml
connectors:
  forward:
service:
  pipelines:
    traces/in:        {receivers: [otlp], processors: [memory_limiter, k8s_attributes], exporters: [forward]}
    traces/dynatrace: {receivers: [forward], processors: [redaction], exporters: [otlp_http]}
    traces/archive:   {receivers: [forward], exporters: [kafka]}
```

## Securing the inbound endpoint

An OTLP receiver on `0.0.0.0` accepts anyone; binding to `localhost` is stronger than any token. Otherwise require one (read from `filename` at runtime, so rotation needs no restart):

```yaml
extensions:
  bearertokenauth/server: {filename: /etc/otelcol/auth-token, scheme: Bearer}
receivers:
  otlp:
    protocols:
      grpc: {endpoint: "0.0.0.0:4317", auth: {authenticator: bearertokenauth/server}}
      http: {endpoint: "0.0.0.0:4318", auth: {authenticator: bearertokenauth/server}}   # same auth block
service: {extensions: [bearertokenauth/server]}
```

## Self-monitoring
```yaml
extensions:
  health_check: {endpoint: "0.0.0.0:13133"}
  zpages: {endpoint: "localhost:55679"}   # unauthenticated; keep on localhost
service:
  extensions: [health_check, zpages]
  telemetry:
    metrics:
      level: detailed
      readers:
        - periodic: {interval: 10000, timeout: 5000, exporter: {otlp: {protocol: http/protobuf, temporality_preference: delta, endpoint: "${env:DT_ENDPOINT}"}}}
```

`level: detailed` is what the Dynatrace self-monitoring dashboards expect; `temporality_preference: delta` is required as for any metric. Dropped-item and queue counters are how silent loss (memory limiter shedding, full queue) becomes visible. `service.telemetry.resource` can carry `k8s.*` attributes from env vars.
