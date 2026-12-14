# PMI Datasource

PMI (Performance Monitoring Infrastructure) datasource syntax: IBM middleware, mainly WebSphere Application Server, collected by OneAgent on the host. Requires the plan's datasource type PMI and the flow in [datasource](datasource.md).

Schema: `pmi.schema.json`. No group, subgroup, metric or dimension limits. `group` and `subgroup` labels are for humans only.

## Structure

`pmi:` > `groups` (required) > `subgroups`. A subgroup has a required `modulepath` and metrics.

```yaml
pmi:
  groups:
    - group: "Thread Pools"
      subgroups:
        - subgroup: "Pool Stats"
          modulepath:
            - "threadPoolModule"
            - "*"
          dimensions:
            - key: pool.name
              value: "modulepathwildcards"
          metrics:
            - key: my.extension.threadpool.active
              type: gauge
              value:
                statisticName: ActiveCount
                statisticType: BoundedRangeStatistic
                valueName: Current
            - key: my.extension.threadpool.hung_threads
              type: gauge
              featureSet: advanced          # overrides the parent; only when this metric differs
              value:
                statisticName: DeclaredThreadHungCount
                statisticType: BoundedRangeStatistic
                valueName: Current
```

## modulepath

Array of strings forming a hierarchical path to the PMI module; `*` matches all instances at that level.

| modulepath | Data |
|---|---|
| `["jvmRuntimeModule"]` | JVM heap, GC, class loading |
| `["threadPoolModule", "*"]` | Thread pool stats per pool |
| `["servletSessionsModule", "*"]` | HTTP sessions per app |
| `["webAppModule", "*", "*"]` | Web application request/error stats |
| `["beanModule", "*"]` | EJB container |
| `["connectionPoolModule", "*"]` | JDBC pool per data source |

## Dimensions

| `value` | Meaning |
|---|---|
| `modulepathwildcards` | All `*` segments of the modulepath joined with `.` as one value |
| `const:{text}` | Constant |
| `var:{var-id}` | Runtime variable, e.g. `var:nodeName` |

Use `modulepathwildcards` whenever the path contains `*`, to tell instances apart.

## Metrics

Each metric requires `key`, `type`, and `value` (an object, not a string): `statisticName`, `statisticType`, `valueName`.

`type`: `gauge`; `count` (monotonic, delta computed); `gauge_statcounter` (cumulative source as a running total, JMX/PMI only; prefer `count` when the per-interval rate matters).

`valueName` must pair with the `statisticType`:

| `statisticType` | Supported `valueName` |
|---|---|
| `CountStatistic` | `Count` |
| `DoubleStatistic` | `Current` |
| `BoundedRangeStatistic` | `Current`, `LowWaterMark`, `HighWaterMark`, `LowerBound`, `UpperBound` |
| `TimeStatistic` | `Total`, `Mean`, `Min`, `Max`, `SumOfSquares`, `Count` |
| `AverageStatistic` | `Total`, `Mean`, `Min`, `Max`, `SumOfSquares`, `Count` |
| `RangeStatistic` | `Current`, `LowWaterMark`, `HighWaterMark`, `Mean`, `Min`, `Max`, `Count` |

`Integral` also exists in the `valueName` enum. Confirm statistic names and types in the WebSphere admin console (Monitoring and Tuning > Performance Monitoring Infrastructure).

## Feature sets

`featureSet` on group or subgroup, or on a single metric that differs from its parent (as above); see [datasource](datasource.md), Feature sets. Never `featureSet: default`.
