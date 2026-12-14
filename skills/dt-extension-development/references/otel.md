# OpenTelemetry collector configuration

Authoring a Dynatrace OpenTelemetry Collector config (`dynatrace-otel-collector`: standard OTel YAML, exports to Dynatrace over OTLP/HTTP). Prerequisite: a requirement, or a `*-extension-plan.md` for a metadata extension. Datasource extensions collect data themselves, so this does not apply to them; for a metadata extension it is a deliverable parallel to topology, screens, dashboards and alerts.

## Establish the requirement

Pin down (ask only what is unclear): signals (traces, metrics, logs); sources (OTLP, Prometheus, host, StatsD, syslog, files, journald, Jaeger, Zipkin, Kafka, NetFlow, Kubernetes APIs); where it runs (host, sidecar, Kubernetes DaemonSet or Deployment, gateway); destination (Dynatrace only, or also others).

If a plan exists, read:

- `### Metrics by Feature Set`: the `Metric key` column is the authority for every key this pipeline emits; the `Type` column marks histograms.
- `### Ingest Path`: names the collector as ingest owner.

No plan: keys are whatever the receivers produce; do not block on a plan. Existing config: edit in place, do not regenerate.

## Deliverable

- **Location:** `otel/{technology}-collector.yaml` at the extension repository root, beside `extension/` and never inside it: the build packages `extension/`, and the collector config is deployed by whoever runs the collector, not shipped with the extension. `{technology}` is the slug of the plan file name. A Kubernetes operator manifest is `otel/{technology}-collector.k8s.yaml`.
- **Existing config:** edit it in place at its current path; the location rule applies only to files created here.
- **No secrets in the file:** it is committed. Tokens and credentials are `${env:NAME}` references only (see Exporting to Dynatrace).
- **Hand-off:** report the path with the prerequisites the config assumes (token scope, receiver enabled, env vars). They match what the plan lists under `### Ingest Path`.

## Routing

| Request | Read |
|---|---|
| Prometheus, host metrics, StatsD, delta temporality, histogram extraction, span metrics | [otel/metrics.md](otel/metrics.md) (rules shared with other steps: [metrics](metrics.md)) |
| Log files, syslog, journald, Fluent forward, NetFlow, log structure in Dynatrace | [otel/logs.md](otel/logs.md) |
| OTLP, Jaeger, Zipkin ingest, sampling, load-balanced tail sampling | [otel/traces.md](otel/traces.md) |
| Anything in Kubernetes (operator manifest, enrichment, cluster metrics, pod logs, events) | [otel/kubernetes.md](otel/kubernetes.md), plus the file for the signal |
| OTTL, filtering, masking/redaction, batching, queues, retries, multiple backends, inbound auth, self-monitoring | [otel/data-handling.md](otel/data-handling.md) |

## Config anatomy

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
receivers:
  otlp:
    protocols:
      grpc: {endpoint: "0.0.0.0:4317"}
      http: {endpoint: "0.0.0.0:4318"}
processors:
  cumulative_to_delta:
    max_staleness: 25h
exporters:
  otlp_http:
    endpoint: "${env:DT_ENDPOINT}"
    headers:
      Authorization: "Api-Token ${env:DT_API_TOKEN}"
service:
  extensions: [health_check]
  pipelines:
    traces:  {receivers: [otlp], exporters: [otlp_http]}
    metrics: {receivers: [otlp], processors: [cumulative_to_delta], exporters: [otlp_http]}
    logs:    {receivers: [otlp], exporters: [otlp_http]}
```

- A component runs only when listed under `service.pipelines` or `service.extensions`; a defined-but-unlisted one is silently inert.
- Receivers and exporters are shared across pipelines; processors are instantiated per pipeline (three pipelines naming one `transform` = three instances).
- Processor list order is execution order.
- Multiple instances use `type/name` (`host_metrics/1m`, `transform/masking`); pipelines too (`metrics/node`).
- Distributions: Dynatrace (`dynatrace-otel-collector`, default, supported), Core (protocol conversion only), Contrib (testing only), Collector Builder (custom build). Minor versions are supported three months; pin a version.
- Agent mode (host, sidecar, DaemonSet) collects local resources; gateway mode centralizes egress, batching, tail sampling and the token. They chain: agents forward to a gateway, which exports to Dynatrace.

## Exporting to Dynatrace

`DT_ENDPOINT` is the OTLP base URL ending in `/api/v2/otlp`:

| Target | Endpoint |
|---|---|
| SaaS | `https://{env-id}.live.dynatrace.com/api/v2/otlp` |
| ActiveGate | `https://{activegate}:9999/e/{env-id}/api/v2/otlp` |

| Signal | Token scope |
|---|---|
| Traces | `openTelemetryTrace.ingest` |
| Metrics | `metrics.ingest` |
| Logs | `logs.ingest` |

- Use `otlp_http` at the Dynatrace boundary (the endpoint speaks OTLP/HTTP); `otlp_grpc` is for collector-to-collector.
- Never hard-code the token: `${env:DT_API_TOKEN}` (Kubernetes: a Secret via `envFrom`).
- One exporter block referenced by all pipelines.

## Component ids

Use canonical snake_case ids. Many accept the compact upstream alias, but those marked "rejected" do not. Confirm with `dynatrace-otel-collector components`.

| Kind | Canonical ids |
|---|---|
| Receivers | `otlp`, `prometheus`, `host_metrics`, `file_log`, `syslog`, `journald` (Linux only), `fluent_forward`, `statsd`, `jaeger`, `zipkin`, `netflow` (logs), `kafka`, `kafka_metrics`, `k8s_cluster`, `k8s_events`, `k8s_objects`, `kubelet_stats` |
| Processors | `batch`, `memory_limiter`, `cumulative_to_delta`, `metric_start_time`, `transform`, `filter`, `attributes`, `resource`, `resource_detection`, `k8s_attributes`, `tail_sampling`, `probabilistic_sampler`, `redaction`, `gen_ai_normalizer` (alias `genainormalizer` rejected) |
| Exporters | `otlp_http` (alias `otlphttp`), `otlp_grpc` (alias `otlp`), `load_balancing`, `kafka`, `debug` (never ship enabled) |
| Connectors | `span_metrics`, `forward` |
| Extensions | `health_check` (`healthcheck` rejected), `file_storage` (`filestorage` rejected), `zpages`, `bearertokenauth`, `k8s_leader_elector` |

Alpha (shape may change between versions; pin the collector): `filter`, `redaction`, `journald`, `netflow`, `span_metrics`, `gen_ai_normalizer`, `k8s_events`, `file_storage`.

## Environment and config sources

`${env:VAR}` is substituted textually before parsing: quote it inside flow sequences (`["${env:NS}"]`, not `[${env:NS}]`). `--config` accepts several providers (later overrides earlier): `file:`, `env:`, `yaml:` (`--config="yaml:service::telemetry::logs::level: debug"`), `http(s):`, and `eec:` (supplied by the Dynatrace Extension Execution Controller).

## Rules

- Processor order: `memory_limiter` first, enrichment next, then filter/mask, `cumulative_to_delta` for metrics, batching last. Enrich before anything that filters on enriched attributes.
- Metrics need delta temporality; cumulative is accepted and wrong. See [otel/metrics.md](otel/metrics.md).
- Metric keys come from the plan verbatim: every exported key must match the `Metric key` column byte for byte. Do not rename, re-case, normalize or re-prefix. Rename only where the plan itself records an ingest-side fix (illegal `dt.*` prefix, `:` in the name, reserved `*.hist` suffix), exactly as stated. The one sanctioned derivation is the histogram suffix set ([metrics](metrics.md)).
- `collection_interval` and `scrape_interval` on every receiver >= `60s` (finer data costs more than it helps). Exempt: connector `metrics_flush_interval`, `service.telemetry.metrics.readers` `interval`.
- Set `error_mode: ignore` on every `transform` and `filter`.
- Bind receivers to `localhost` (or the pod IP) when clients are local; `0.0.0.0` exposes the port.
- Add `health_check` to every deployment. Remove `debug` before shipping.
- Build incrementally: smallest working pipeline, validate, add processors one at a time.

## Verification

1. Reconcile keys (skip with no plan). List every key exported after all `transform` and `filter` steps (a late `replace_pattern` is how keys drift) and compare with the plan:
   - non-histogram row: one plan key = one exported key, identical;
   - `histogram` row: plan key plus suffixes `{key}_count`, `{key}_sum.count`, `{key}_bucket.count` (which exist depends on bucket handling, see [otel/metrics.md](otel/metrics.md));
   - exported-but-unplanned or planned-but-unexported is a defect: say whether pipeline or plan is wrong.
2. Run the binary (catches unknown ids, misspelled keys, dangling pipeline references):

```bash
export DT_ENDPOINT="https://abc12345.live.dynatrace.com/api/v2/otlp"
export DT_API_TOKEN="dummy-for-validation"
dynatrace-otel-collector validate --config=file:./config.yaml
```

Silence means valid. For Kubernetes, extract `spec.config` first ([otel/kubernetes.md](otel/kubernetes.md)). Expected non-problems off-target: `journald is only supported on linux`; `KUBERNETES_SERVICE_HOST ... must be defined`. Limits: `validate` does not check component-internal semantics (an invalid `tail_sampling` policy type passes) and never sees metric key names, hence step 1 is manual.

Hand back: pipelines and what flows through each; plan key to exported key mapping (and any plan key the pipeline cannot produce); token scopes actually used; env vars the operator must supply; for Kubernetes, RBAC and DaemonSet/Deployment shape; anything deliberately dropped, sampled or filtered.
