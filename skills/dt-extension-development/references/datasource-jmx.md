# JMX Datasource

JMX datasource syntax: MBean queries on Java processes through the Java special agent (child of OneAgent). Requires the plan's datasource type JMX and the flow in [datasource](datasource.md).

Schema: `jmx.schema.json`. No group, subgroup, metric or dimension limits (the schema sets no `maxItems`; it requires only at least one entry in `groups` and each `subgroups`).

## Structure

`jmx:` > `groups` > `subgroups`. Each subgroup is one MBean query plus metrics and dimensions. `group` and `subgroup` labels are for humans only and ignored at runtime.

```yaml
jmx:
  groups:
    - group: "Memory"
      subgroups:
        - subgroup: "Heap Memory"
          query: "java.lang:type=Memory"
          dimensions:
            - key: memory_type
              value: "const:heap"
          metrics:
            - key: my.extension.jvm.heap.used
              value:
                attribute: "HeapMemoryUsage"
                accessor: "getUsed()"
              type: gauge
    - group: "GC"
      featureSet: advanced
      subgroups:
        - query: "java.lang:type=GarbageCollector,name=*"
          dimensions:
            - key: gc_name
              value: "property:name"
          metrics:
            - key: my.extension.jvm.gc.collections
              value: "attribute:CollectionCount"
              type: count
```

## Query

`query` is an MBean object name `{domain}:{key-properties}`. Use `*` in a key property value to match several MBeans (`java.lang:type=GarbageCollector,name=*`, one series set per collector).

`queryFilters` narrow the query with activation variables:

```yaml
- query: "com.example:type=Cache,name=*"
  queryFilters:
    - field: name
      filter: "var:cacheName"
```

## Value prefixes

| Context | Form | Source |
|---|---|---|
| Dimension | `const:{text}` | Constant |
| Dimension | `var:{var-id}` | Activation variable |
| Dimension | `property:{key}` | Object-name key property (e.g. `property:name`) |
| Dimension | `attribute:{attr}` | String attribute |
| Metric | `const:{integer}` | Constant |
| Metric | `attribute:{attr}` | Numeric attribute |
| Either | `{attribute: "A", accessor: "getUsed()"}` object | Accessor chain on a composite or nested attribute, e.g. `get(0)` |

Dimension keys: see [metrics](metrics.md), Dimension keys.

## Metric types

| Type | Use |
|---|---|
| `gauge` | Point-in-time value |
| `count` | Monotonic counter; delta computed (`CollectionCount`, `BytesReceived`) |
| `gauge_statcounter` | Cumulative source reported as a running total without delta. JMX and PMI only. Prefer `count` unless the running total is the point |

## Feature sets

`featureSet` on group or subgroup; see [datasource](datasource.md), Feature sets. Never `featureSet: default`. Use `property:{key}` dimensions to split by MBean instance.
