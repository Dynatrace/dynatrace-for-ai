# OpenTelemetry collector on Kubernetes

Kubernetes-specific collector setup; prerequisite: the anatomy and export block in [otel](../otel.md). Signal detail: [metrics](metrics.md), [logs](logs.md), [traces](traces.md).

## Deliverable is an OpenTelemetryCollector manifest

The OpenTelemetry Operator builds the workload from an `OpenTelemetryCollector` resource; collector YAML lives under `spec.config` (structured YAML in `v1beta1`; `v1alpha1` used a string block, and mixing fails to apply). Deliver a manifest, not a bare config. Gateway envelope:

```yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata: {name: dynatrace-otel}
spec:
  mode: "deployment"
  image: "ghcr.io/dynatrace/dynatrace-otel-collector/dynatrace-otel-collector:0.53.1"
  envFrom:
  - secretRef: {name: dynatrace-otelcol-dt-api-credentials}   # DT_ENDPOINT, DT_API_TOKEN
  env:
  - {name: MY_POD_IP, valueFrom: {fieldRef: {fieldPath: status.podIP}}}
  resources: {limits: {memory: 512Mi}}
  config:
    receivers:
      otlp:
        protocols:
          grpc: {endpoint: "${env:MY_POD_IP}:4317"}
          http: {endpoint: "${env:MY_POD_IP}:4318"}
    exporters:
      otlp_http:
        endpoint: "${env:DT_ENDPOINT}"
        headers: {Authorization: "Api-Token ${env:DT_API_TOKEN}"}
    service:
      pipelines:
        traces: {receivers: [otlp], exporters: [otlp_http]}   # metrics, logs likewise
```

Agent variant: `mode: "daemonset"` plus `K8S_NODE_NAME` (`spec.nodeName`) and `POD_NAMESPACE` (`metadata.namespace`) field refs. Later fragments are `spec.config` content unless they start at `spec`.

| `spec` field | Note |
|---|---|
| `mode` | `daemonset`, `deployment`, `statefulset`, `sidecar`; decides which receivers are possible |
| `image` | Pin the Dynatrace distribution; omitted, the operator runs its own default build and every Dynatrace component id fails to resolve |
| `env` / `envFrom` | Downward-API field refs and plain values (`CLUSTER_NAME`); `secretRef` for credentials |
| `resources` | Keep `memory_limiter.limit_mib` below the memory limit so backpressure precedes OOMKill |
| `serviceAccount` | RBAC for `auth_type: serviceAccount` receivers; unset, the operator uses `{metadata.name}-collector`, so bind the ClusterRole to whichever applies or get 403s |
| `replicas` | `deployment` only; more than one needs `k8s_leader_elector`; a DaemonSet needs `tolerations` to cover tainted nodes |

Container ports derive from receivers; do not declare `ports`. The operator validates structure, not component ids: a misspelled id applies cleanly and appears as `CrashLoopBackOff` (reason in `kubectl logs`).

### Prometheus scraping: targetAllocator
Discovers targets, shards them across replicas and rewrites the `prometheus` receiver scrape config. Sibling of `config`; runs as its own Deployment needing its own ServiceAccount and RBAC; sharding needs more than one replica, hence `statefulset`. Receiver details: [metrics](metrics.md).

```yaml
spec:
  mode: "statefulset"
  targetAllocator: {enabled: true, serviceAccount: dynatrace-otel-targetallocator, prometheusCR: {enabled: true}}  # prometheusCR also discovers ServiceMonitor and PodMonitor
```

## Two workloads

- Per node (`mode: daemonset`): `kubelet_stats`, `file_log` (pod logs), `host_metrics`.
- Per cluster (`mode: deployment`, one active): `k8s_cluster`, `k8s_events`, `k8s_objects`.

A DaemonSet running cluster receivers duplicates every cluster metric per node. For a replicated Deployment use leader election; receivers opt in by naming the extension (without the key they collect on every replica):

```yaml
extensions:
  k8s_leader_elector: {auth_type: serviceAccount, lease_name: otel-k8s-monitoring, lease_namespace: "${env:POD_NAMESPACE}"}
receivers:
  k8s_cluster: {auth_type: serviceAccount, collection_interval: 60s, k8s_leader_elector: k8s_leader_elector}
service:
  extensions: [k8s_leader_elector]
```

## Enrichment

`k8s_attributes` attaches pod metadata so records resolve to workloads. It must run before any `transform` reading what it adds.

```yaml
processors:
  k8s_attributes:
    extract:
      metadata: [k8s.pod.name, k8s.pod.uid, k8s.pod.ip, k8s.deployment.name, k8s.replicaset.name,
                 k8s.statefulset.name, k8s.daemonset.name, k8s.job.name, k8s.cronjob.name,
                 k8s.namespace.name, k8s.node.name, k8s.cluster.uid, k8s.container.name]
      annotations:
        - {from: pod, key_regex: "metadata.dynatrace.com/(.*)", tag_name: "$$1"}
        - {from: pod, key: metadata.dynatrace.com, tag_name: metadata.dynatrace.com}
    pod_association:
      - sources: [{from: resource_attribute, name: k8s.pod.name}, {from: resource_attribute, name: k8s.namespace.name}]
      - sources: [{from: resource_attribute, name: k8s.pod.ip}]
      - sources: [{from: resource_attribute, name: k8s.pod.uid}]
      - sources: [{from: connection}]
```

- `pod_association` is an ordered fallback list, most specific first (IP can be reused after a pod dies; `connection` is last resort). Reversed order silently attaches the wrong pod.
- `$$1`: `$$` escapes the substitution character so the capture group reaches the processor.
- The `metadata.dynatrace.com` annotation is a JSON string carrying Dynatrace context. In a `transform` `resource`-context statement list (`error_mode: ignore`), merge it then delete the raw key:

```text
merge_maps(attributes, ParseJSON(attributes["metadata.dynatrace.com"]), "upsert") where IsMatch(attributes["metadata.dynatrace.com"], "^\\{")
delete_key(attributes, "metadata.dynatrace.com")
```

### Workload normalization

Dynatrace expects one `k8s.workload.kind` / `k8s.workload.name` pair. Later `set` wins, so order the controllers job, cronjob, daemonset, statefulset, replicaset, deployment (a Job created by a CronJob carries both; the CronJob wins). Then delete the per-controller keys. Share across signals with an anchor:

```yaml
processors:
  transform/workload:
    error_mode: ignore
    metric_statements: &k8s_workload
      - context: resource
        statements:
          - set(attributes["k8s.cluster.name"], "${env:CLUSTER_NAME}")
          - set(attributes["k8s.workload.kind"], "job") where IsString(attributes["k8s.job.name"])
          - set(attributes["k8s.workload.name"], attributes["k8s.job.name"]) where IsString(attributes["k8s.job.name"])
          # same kind/name pair per remaining controller in that order, then delete_key each k8s.{controller}.name
    trace_statements: *k8s_workload
    log_statements: *k8s_workload
```

`k8s.cluster.name` is not discoverable from the API; supply `CLUSTER_NAME` or multi-cluster telemetry is indistinguishable.

## Receivers

`kubelet_stats` (per node; `node` must be this node):

```yaml
receivers:
  kubelet_stats:
    auth_type: serviceAccount
    collection_interval: 60s
    node: "${env:K8S_NODE_NAME}"
    endpoint: "https://${env:K8S_NODE_NAME}:10250"
    insecure_skip_verify: true
    k8s_api_config: {auth_type: serviceAccount}
    metric_groups: [node, pod, container, volume]
    extra_metadata_labels: [k8s.volume.type]
    metrics:   # off by default and the useful ones; likewise k8s.container.*
      k8s.pod.cpu_limit_utilization: {enabled: true}
      k8s.pod.memory_limit_utilization: {enabled: true}
```

Drop the `volume` group, or use `filter` conditions on `resource.attributes["k8s.volume.type"]` (`nil`, `configMap`, `emptyDir`, `secret`) to remove ephemeral volumes.

`k8s_cluster` (enable `k8s.pod.status_reason` to surface Evicted/OOMKilled):

```yaml
receivers:
  k8s_cluster: {auth_type: serviceAccount, collection_interval: 60s, allocatable_types_to_report: [cpu, memory, pods],
                node_conditions_to_report: [Ready, MemoryPressure, PIDPressure, DiskPressure, NetworkUnavailable],
                metrics: {k8s.node.condition: {enabled: true}, k8s.pod.status_reason: {enabled: true}}}
```

`k8s_events` and `k8s_objects` feed a logs pipeline. Omit `namespaces` to watch the whole cluster; `watch` streams, `pull` snapshots; scope with `label_selector` and `namespaces` (volume grows fast):

```yaml
receivers:
  k8s_events: {auth_type: serviceAccount, namespaces: ["${env:NAMESPACE}"]}   # quoted, else YAML resolution fails
  k8s_objects:
    objects:
      - {name: namespaces, mode: pull}
      - {name: pods, mode: watch, namespaces: ["${env:NAMESPACE}"], label_selector: "app in (busybox)"}
```

Pod logs are node files (DaemonSet). The `container` operator parses the CRI/Docker envelope and extracts path metadata used for pod association. Mount hostPath `/var/log/pods` read-only via `volumes`/`volumeMounts` (missing, the glob matches nothing with no error), plus a durable hostPath such as `/var/lib/otelcol` (`type: DirectoryOrCreate`) for `file_storage`, else checkpoints die with the pod ([logs](logs.md)).

```yaml
receivers:
  file_log:
    include: ["/var/log/pods/*/*/*.log"]
    include_file_path: true
    start_at: end
    storage: file_storage
    operators: [{id: container-parser, type: container}]
```

## Pipelines
- Cluster Deployment (`replicas: 1`, leader elector): metrics `[k8s_cluster]`, logs `[k8s_events]`. Node DaemonSet: metrics `[kubelet_stats]`, logs `[file_log]`, no leader elector (per-node receivers must run everywhere), short `pod_association` (name + namespace, then `connection`).
- Processors per pipeline: `[memory_limiter, k8s_attributes, transform/workload]`, plus `cumulative_to_delta` last on metrics only; all export via `otlp_http`.

## Prerequisites

- OpenTelemetry Operator (with cert-manager), else the `OpenTelemetryCollector` kind does not exist; Secret with `DT_ENDPOINT` and `DT_API_TOKEN`.
- ClusterRole with `get`/`list`/`watch` on collected resources (pods, nodes, namespaces, events, extracted workload kinds); `kubelet_stats` also needs `get` on `nodes/stats` and `nodes/pods` (for `extra_metadata_labels` and `*_limit_utilization`), and `get` on `persistentvolumeclaims`/`persistentvolumes` when `k8s_api_config` is set.
- `k8s_leader_elector`: Lease permission (`coordination.k8s.io`: `get`, `list`, `watch`, `create`, `update`) in the collector namespace. `spec.env`: `K8S_NODE_NAME` (`spec.nodeName`), `POD_NAMESPACE` (`metadata.namespace`), `MY_POD_IP` (`status.podIP`), `CLUSTER_NAME` (plain value).

## Validating a manifest

`validate` reads a collector config, not a custom resource (it fails on `apiVersion`). Extract `spec.config`, validate it, then check the envelope:

```bash
export DT_ENDPOINT="https://abc12345.live.dynatrace.com/api/v2/otlp" DT_API_TOKEN="dummy-for-validation"
yq '.spec.config' collector.yaml > "$TMPDIR/otelcol-config.yaml"
dynatrace-otel-collector validate --config="file:$TMPDIR/otelcol-config.yaml"
kubectl apply --dry-run=server -f collector.yaml    # needs the Operator; --dry-run=client checks only YAML and apiVersion/kind
```

If `spec.config` lacks `receivers`, `exporters` and `service` at top level, a fragment was pasted at the wrong depth. Kubernetes receivers fail off-cluster with `KUBERNETES_SERVICE_HOST ... must be defined`; that is the environment, not the config.
