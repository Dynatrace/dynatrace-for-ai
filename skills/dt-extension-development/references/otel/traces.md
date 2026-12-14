# Traces in the collector

Span ingest, sampling and enrichment; prerequisite: [otel](../otel.md).

## Receiving spans

`otlp` is the only Stable trace receiver (gRPC 4317, HTTP 4318). Declare at least one protocol (a bare `otlp:` errors with `must specify at least one protocol`) and only the ones needed; each is an open port.

The Dynatrace endpoint speaks OTLP/HTTP. An SDK that can only export gRPC works through a collector that receives `grpc` and exports `otlp_http`; no processors are needed.

Jaeger and Zipkin can share a pipeline with OTLP for gradual migration:

```yaml
receivers:
  jaeger: {protocols: {grpc: {endpoint: "0.0.0.0:14250"}}}
  zipkin: {endpoint: "0.0.0.0:9411"}
  otlp: {protocols: {grpc: {endpoint: "0.0.0.0:4317"}}}
service:
  pipelines:
    traces: {receivers: [otlp, jaeger, zipkin], exporters: [otlp_http]}
```

## Sampling

| | `probabilistic_sampler` | `tail_sampling` |
|---|---|---|
| Decides | Per span on arrival, by trace-ID hash | Per trace after buffering |
| Content-based | No | Yes (errors, latency, attributes) |
| Memory | Negligible | Buffers spans for `decision_wait` |

```yaml
processors:
  probabilistic_sampler:
    sampling_percentage: 10
  tail_sampling:
    decision_wait: 30s
    policies:
      - {name: keep-errors, type: status_code, status_code: {status_codes: [ERROR, UNSET]}}
      - {name: keep-slow-traces, type: latency, latency: {threshold_ms: 500}}
```

- Policies are OR'd: a trace is kept if any policy keeps it. `type: always_sample` is a deliberate no-op.
- `decision_wait` must exceed the traces you care about (above the p99), or slow traces are judged on partial data; it also drives memory. Always pair `tail_sampling` with `memory_limiter`.
- `validate` does not check policy `type`; an unknown type fails at runtime.
- Sample as late as possible (on the single exporting gateway); agent-side sampling discards unrecoverable data.
- If `span_metrics` ([metrics](metrics.md)) is fed from a sampled pipeline it describes the sample; branch so it sees unsampled spans.

### Scaling tail sampling

Every span of a trace must reach the same instance; round-robin across replicas makes decisions on fragments with no error. Use a two-tier setup: a front tier routes by trace ID, a back tier runs `tail_sampling` and exports to Dynatrace.

```yaml
# Front tier: routes, does not sample
exporters:
  load_balancing:
    routing_key: traceID
    protocol: {otlp: {tls: {insecure: true}}}
    resolver: {k8s: {service: otel-sampling-tier, ports: [4317]}}
service:
  pipelines:
    traces: {receivers: [otlp], exporters: [load_balancing]}
```

| Pipeline | Valid `routing_key` |
|---|---|
| traces | `traceID`, `service` |
| metrics | `service`, `resource`, `metric`, `streamID` |

`traceID` on a metrics pipeline is rejected. Resolvers: `static` (`hostnames`), `dns` (`hostname`), `k8s` (`service`), `aws_cloud_map`. The same mechanism pins series to one replica for stateful metric processing ([metrics](metrics.md)).

## Enrichment

```yaml
processors:
  resource_detection:
    detectors: [dynatrace]
    override: false
```

The `dynatrace` detector reads OneAgent host metadata so spans link to existing host and process entities; `override: false` keeps attributes the application set. In Kubernetes also add `k8s_attributes` ([kubernetes](kubernetes.md)).
