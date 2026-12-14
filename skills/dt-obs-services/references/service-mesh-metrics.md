# Service Mesh Metrics

Monitor service mesh ingress performance, failures, and traffic patterns.

**Contents:**

- [Mesh Response Time](#mesh-response-time)
- [Mesh Failures](#mesh-failures)
- [Mesh Traffic](#mesh-traffic)
- [Mesh Kubernetes Context](#mesh-kubernetes-context)

### Mesh Response Time

#### Basic Mesh Performance

```dql
timeseries response_time = avg(dt.service.request.service_mesh.response_time), by: {dt.service.name}
| fieldsAdd avg_response_ms = arrayAvg(response_time) / 1000
| sort avg_response_ms desc

```

**Key Metrics:**

- `dt.service.request.service_mesh.response_time`: Mesh ingress response time (microseconds)
- `dt.service.request.service_mesh.count`: Mesh request count
- `dt.service.request.service_mesh.failure_count`: Mesh failure count

#### Mesh vs Direct Overhead

```dql
timeseries {
    direct_p95 = percentile(dt.service.request.response_time, 95),
    mesh_p95 = percentile(dt.service.request.service_mesh.response_time, 95)
  }, by: {dt.service.name}
| fieldsAdd direct_p95_ms = direct_p95[] / 1000, mesh_p95_ms = mesh_p95[] / 1000
| fieldsAdd mesh_overhead = mesh_p95_ms[] - direct_p95_ms[]
| filter arrayAvg(mesh_overhead) > 0
| sort mesh_overhead desc
```

#### Mesh Performance Degradation

```dql
timeseries recent_avg = avg(dt.service.request.service_mesh.response_time), by: {dt.service.name}, from: now() - 15m
| fieldsAdd recent_avg_ms = arrayAvg(recent_avg) / 1000
| append [
  timeseries baseline_avg = avg(dt.service.request.service_mesh.response_time), by: {dt.service.name}, from: now() - 30m, to: now() - 15m
  | fieldsAdd baseline_avg_ms = arrayAvg(baseline_avg) / 1000
]
| summarize {recent_avg_ms = takeMax(recent_avg_ms), baseline_avg_ms = takeMax(baseline_avg_ms)}, by: {dt.service.name}
| fieldsAdd degradation_pct = (recent_avg_ms - baseline_avg_ms) * 100 / baseline_avg_ms
| filter degradation_pct > 30
| sort degradation_pct desc
```

### Mesh Failures

#### Mesh Error Rate

```dql
timeseries {
    total_requests = sum(dt.service.request.service_mesh.count),
    failures = sum(dt.service.request.service_mesh.failure_count)
  }, by: {dt.service.name}
| fieldsAdd error_rate_pct = (failures[] * 100.0) / total_requests[]
| filter arrayAvg(error_rate_pct) > 0

```

#### Mesh Failures by Status Code

```dql
timeseries {
    requests = sum(dt.service.request.service_mesh.count),
    failures = sum(dt.service.request.service_mesh.failure_count)
  }, by: {dt.service.name, http.response.status_code}
| fieldsAdd failure_pct = (failures[] * 100.0) / requests[]

```

### Mesh Traffic

#### Mesh Request Volume

```dql
timeseries requests = sum(dt.service.request.service_mesh.count), by: {dt.service.name}
| fieldsAdd total_requests = arraySum(requests)
| sort total_requests desc

```

#### Mesh gRPC Traffic

```dql
timeseries {
    requests = sum(dt.service.request.service_mesh.count),
    failures = sum(dt.service.request.service_mesh.failure_count)
  }, by: {dt.service.name, rpc.grpc.status_code}
| filter isNotNull(rpc.grpc.status_code)

```

### Mesh Kubernetes Context

#### Mesh Performance by Workload

```dql
timeseries {
    response_time = avg(dt.service.request.service_mesh.response_time),
    failures = sum(dt.service.request.service_mesh.failure_count),
    total = sum(dt.service.request.service_mesh.count)
  }, by: {k8s.workload.name, k8s.namespace.name}
| fieldsAdd response_time_ms = response_time[] / 1000, error_rate = failures[] * 100.0 / total[]
```

#### Mesh Multi-Cluster Performance

```dql
timeseries {
    avg_response = avg(dt.service.request.service_mesh.response_time),
    p95_response = percentile(dt.service.request.service_mesh.response_time, 95)
  }, by: {k8s.cluster.name, dt.service.name}
| fieldsAdd avg_response_ms = avg_response[] / 1000, p95_response_ms = p95_response[] / 1000
```

---

**← Back to**: [Application Services Skill](../SKILL.md) · [Service Metrics Catalog](service-metrics-catalog.md)
