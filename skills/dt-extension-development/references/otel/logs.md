# Logs in the collector

Log files, syslog, journald, Fluent forward, NetFlow and log structure in Dynatrace; prerequisite: [otel](../otel.md). Container logs and Kubernetes events build on this: [kubernetes](kubernetes.md).

## Log files

```yaml
receivers:
  file_log:
    include: ["/var/log/app/*.log"]
    include_file_path: true          # adds log.file.path
    start_at: end
    storage: file_storage
    multiline: {line_start_pattern: '^\d{4}-\d{2}-\d{2}'}   # keeps a stack trace as one record
    operators:
      - type: json_parser
        parse_from: body
        timestamp: {parse_from: attributes.ts, layout: "%Y-%m-%dT%H:%M:%S.%fZ"}
        severity: {parse_from: attributes.level}
extensions:
  file_storage: {directory: /var/lib/otelcol/file_storage, create_directory: true}
service: {extensions: [file_storage], pipelines: {logs: {receivers: [file_log], exporters: [otlp_http]}}}
```

- `start_at: end` reads new lines only; `beginning` replays the whole file on first sight (backfill only).
- Without `storage`, offsets live in memory and a restart duplicates or skips records. Always pair `file_log` with `file_storage`.
- Parse timestamp and severity via `operators` (run in order) when the format allows; otherwise Dynatrace uses ingest time and a default severity, breaking ordering and severity filtering.

## Syslog

One receiver per source when sources need different attributes (`syslog/{name}`):

```yaml
receivers:
  syslog/f5:
    tcp: {listen_address: "0.0.0.0:54526"}
    protocol: rfc5424
    operators: [{type: add, field: attributes.device.type, value: f5bigip}]
  syslog/udp:
    udp: {listen_address: "0.0.0.0:54528", add_attributes: true}   # records sender address
    protocol: rfc5424
```

`protocol` is `rfc5424` or `rfc3164` and must match the sender (a mismatch silently misparses). Tag each source with a stable attribute (`device.type`, `log.source`) at ingest; queries and processing rules key on it.

## journald, Fluent forward, NetFlow

```yaml
receivers:
  journald:               # Linux only; fails to build elsewhere, including validate
    directory: /run/log/journal
    priority: info        # filter at source
    start_at: end
    operators: [{type: move, from: body.MESSAGE, to: body.message}]
  fluent_forward: {endpoint: "0.0.0.0:8006"}
  netflow: {scheme: netflow, hostname: 0.0.0.0, port: 2055}
```

Journal fields arrive uppercase-underscore; move at least `body.MESSAGE` (the log text) to a conventional key. `fluent_forward` accepts Fluentd/Fluent Bit so an existing fleet ships without replacement. `netflow` produces flow records as logs; use a `logs` pipeline.

## Log structure in Dynatrace

The OTLP endpoint flattens nested log attributes by default. Override per signal with `logs_endpoint`, a full URL including `/v1/logs` (unlike `endpoint`, a base URL; a bare base URL does not work):

```yaml
exporters:
  otlp_http:
    endpoint: "${env:DT_ENDPOINT}"
    logs_endpoint: "${env:DT_ENDPOINT}/v1/logs?structure=raw"
```

| Value | Behaviour | Use when |
|---|---|---|
| `structure=raw` | Keeps nesting; attributes map to top-level attributes, body to content | Nested JSON where hierarchy matters |
| `structure=flattened` | Maps become dot-joined keys; arrays become strings | Flat logs, or queries expecting dotted keys |

Pick one per tenant; changing it breaks existing queries and processing rules because attribute key shapes change.

Filter volume as early as possible (`priority` on journald, `exclude` globs, `filter`) and mask before logs leave the host: [data-handling](data-handling.md).
