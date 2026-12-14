# Metrics

Shared metric rules for every step: key naming, valid units, histogram handling, calculated metrics, dimension keys, feature sets. Single source; other references link here by heading.

## Keys

Keys are dot-delimited, hierarchical, general to specific: `{technology}.{subsystem}.{measurement}`, e.g. `redis.memory.used`. `my.extension.` in examples is a placeholder for that root.

- `lower_snake_case` within a segment; no camelCase.
- No special characters. A colon is invalid in a plain key and breaks DQL; Prometheus names like `tech:metric_name` map colons to dots.
- No measurement unit in the key (`...net.nic.traffic`, not `..._bits_per_second`); the unit goes in `metadata.unit`.
- No dimension values (host, instance, database, interface names) in the key; they destroy aggregation and filtering.
- No datasource name in the key (`snmp.`, `wmi.`, `pmi.`, `jmx.`, `prometheus.`); the same measurement may later come from another source.
- Singular for a measurement of one thing (`jvm.memory.used`); plural for counting a list of things, instead of a `.count` suffix (`jvm.gc.collections`, not `jvm.gc.collection.count`).
- Name the key for what is measured, not what the source calls it: drop a Prometheus `_total` that is not a total, and a `_seconds` that is really milliseconds.
- Reserved: `dt.*`, `dt.sfm.*` (Dynatrace-owned). Suffixes `*.dist`, `*.distribution`, `*.stat`, `*.stats`, `*.hist`, `*.histogram`, `*.sketch`, `*.summary` are reserved for matching metric types; Grail renames misleadingly suffixed keys. Do not end a key with them unless the type matches.
- Never rename a key after ingestion; queries, dashboards and API consumers break.

Carve-outs:

- Histogram-derived keys (`_count`, `_sum.count`, `_bucket.count`) are dictated by ingest, exempt from the `.count` and separator rules. The base key must still comply.
- `func:` calculated metrics: the colon is legal there; everything after `func:` follows the rules above.
- Metadata extensions (collector-ingested keys): keys are recorded verbatim as ingested; none of the above is applied.

A key change must be applied everywhere it appears: the plan's metric table and `extension.yaml`. Downstream steps read keys from the plan, so a one-sided rename silently desyncs screens, dashboards and alerts.

### Metric types

| `metric.type` | Meaning |
|---|---|
| `gauge` | State of a resource (CPU, free space). Roll-ups: min, max, avg, count. A sum is usually meaningless |
| `count` | Number of events in a timeslot, or sum of event measurements |
| `histogram` | Bucketed observations; see Histograms. Extension datasources that support it: Prometheus |
| `summary`, `distribution` | Reserved; do not declare |

## Units

`metadata.unit` is a closed, case-sensitive enum (134 values, from `metric.metadata.schema.json` in the schema bundle). Anything else fails validation. Groups are for scanning only. Ingest-protocol unit identifiers (lowercase, e.g. `byte`, `second`) are a different vocabulary and are not valid here.

| Group | Values |
|---|---|
| Time | `NanoSecond`, `MicroSecond`, `MilliSecond`, `Second`, `Minute`, `Hour`, `Day`, `Week`, `Month`, `Year`, `SquaredSecond` |
| Rate / frequency | `Hertz`, `PerSecond`, `PerMinute`, `PerHour`, `MilliSecondPerMinute`, `NanoSecondPerMinute` |
| Data size, bits | `Bit`, `KiloBit`, `KibiBit`, `MegaBit`, `MebiBit`, `GigaBit`, `GibiBit` |
| Data size, bytes | `Byte`, `KiloByte`, `KibiByte`, `MegaByte`, `MebiByte`, `GigaByte`, `GibiByte` |
| Throughput, bits | `BitPerSecond`, `BitPerMinute`, `BitPerHour`, and `{Kilo,Kibi,Mega,Mebi,Giga,Gibi}BitPer{Second,Minute,Hour}` |
| Throughput, bytes | `BytePerSecond`, `BytePerMinute`, `BytePerHour`, and `{Kilo,Kibi,Mega,Mebi,Giga,Gibi}BytePer{Second,Minute,Hour}` |
| Proportion | `Ratio`, `Percent`, `Promille` |
| Counting and compute | `Count`, `Cores`, `MilliCores`, `MSU`, `Pixel`, `State` |
| Length | `Metre`, `Inch`, `Foot`, `Yard`, `Mile` |
| Area | `SquareMetre`, `SquareInch`, `SquareFoot`, `SquareYard`, `SquareMile` |
| Volume | `CubicMetre`, `CubicInch`, `CubicFoot`, `Litre` |
| Mass | `Kilogram`, `Gram`, `Tonne`, `Pound` |
| Force and pressure | `Newton`, `PoundForce`, `Pascal`, `KiloPascal`, `PoundForcePerSquareInch`, `Bar` |
| Energy and power | `Joule`, `Watt`, `WattHour`, `KiloWattHour` |
| Electrical and signal | `Ampere`, `Volt`, `Ohm`, `Decibel`, `DecibelMilliWatt` |
| Speed and acceleration | `MetrePerSecond`, `MetrePerHour`, `KiloMetrePerHour`, `MetrePerSecondSquared`, `FootPerSecondSquared` |
| Temperature | `Kelvin`, `Celsius`, `Fahrenheit`, `Rankine` |
| Other SI base | `Mole`, `Candela` |
| Currency | `UnitedStatesDollar`, `Euro`, `BritishPound`, `AustralianDollar`, `CanadianDollar`, `SwissFranc`, `ChineseYuan` |
| Fallback | `Unspecified` |

Choosing:

- `Unspecified` is the only fallback; `NotApplicable` is not in the enum. Prefer `Count` or `Ratio` over `Unspecified` when either fits.
- Decimal and binary prefixes differ: `KiloByte` = 1000, `KibiByte` = 1024. Most memory/disk figures are binary.
- Declare the unit the source emits, not a prettier one. Dynatrace rescales for display; `MegaByte` on a byte-valued series is wrong by 10^6.
- `Ratio` is 0-1, `Percent` is 0-100. Check the sampled magnitude; this is the most common unit error.
- `State` is for enumerated status values (SNMP `ifOperStatus`, up/down), not any small number. A 0/1 status metric is `State`, else `Unspecified`. A dimensionless OTLP `unit: "1"` is `Unspecified`, or `Ratio` if it is a proportion.

Check a whole file against the enum (`EXT` = `extension.yaml`, `SCHEMAS` = schema bundle directory):

```bash
uv run <skill-dir>/scripts/check.py units EXT SCHEMAS
```

The schema bundle wins over this list if they disagree.

## Histograms

A plan row typed `histogram` (Prometheus `histogram` or `summary`) is one row that becomes three ingested series. The key in the plan is the base key, and the base key is never ingested: querying, charting or alerting on it returns no error and no data.

| Part | Derived key | Unit |
|---|---|---|
| Observation count | `{key}_count` | `Count` |
| Sum of observed values | `{key}_sum.count` | the base row's unit (`Second`, `Byte`, ...), not `Count` |
| Per-bucket counts | `{key}_bucket.count` | `Count` |

Classic spelling is exact:

| Correct | Wrong |
|---|---|
| `{key}_count` | `{key}.count` (nonexistent metric) |
| `{key}_sum.count` | `{key}.sum`, `{key}_sum` |
| `{key}_bucket.count` | `{key}.bucket` |
| n/a | `{key}:count` (a selector transformation, not a key) |

- In classic DQL keep the `.count` and backtick-quote derived keys: ``sum(`{key}_sum.count`)``. Ignore shipped extensions whose `dqlQuery` strips `.count` in a classic file.
- **Platform (Grail) files: checked in one case only.** The table above is the classic spelling and stays the default. On one tenant scraping Istio, a metadata extension's Prometheus histograms exist as bare `{key}_bucket`, `{key}_count` and `{key}_sum`, with no `.count` form. A histogram declared by a datasource extension's `metrics:` block was not checked. Before a platform query depends on a derived key, confirm it ([topology-platform](topology-platform.md#verifying-a-key-on-a-tenant)) and keep the classic spelling in classic files. Where this and another rule disagree about a platform file, say so in the report and use what the tenant shows.
- Aggregate with `sum()`, never `avg()`: the series are counts, and `avg()` silently averages across any surviving dimension.
- There is no mean key. Average = `{key}_sum.count` / `{key}_count`. Classic artifacts cannot chart an inline expression with metadata, so declare a `func:` calculated metric (below) whose unit is the base unit. Platform DQL does the division inline.
- `le`: on a `type: histogram` metric it is not yours to declare (Dynatrace splits buckets by it, and it must not be dropped). On explicitly declared `_sum`/`_count` series it is pure cardinality; add it to `droppedDimensions`. A `_bucket.count` query splits `by:{le}`; cumulative buckets must never be stacked (no bar/area/pie).
- Bucket ingestion is off by default, enabled per extension in the advanced monitoring configuration. Anything relying on `_bucket.count` data depends on that setting. Bucket-derived percentiles therefore usually resolve to nothing, and DQL `timeseries percentile` needs DPS with the Metrics powered by Grail rate card. A classic `aggregationType: P90` is a rollup over series, not a bucket percentile.
- Cheaper alternative when no percentiles are needed: skip `histogram` and declare `_sum` and `_count` as explicit `count` metrics, dropping `le`/`quantile`.

Per-step policy for the three series (deliberate, not drift):

| Step | Base key | `_count` / `_sum.count` | `_bucket.count` |
|---|---|---|---|
| plan | recorded once, typed `histogram` | not in the table | not in the table; note if bucket ingestion is enabled |
| datasource | declared once in the datasource block, `type: histogram` | one `metrics:` metadata entry each | metadata entry written (inert until buckets are enabled) |
| screens, dashboards | never charted | charted | only if the plan says buckets are enabled, with a `by:{le}` split |
| alerts | never | alert here | out of scope, never alert on it |
| otel-config | exported base equals the plan key | exported | depends on collector handling; state the choice |

Metadata is written for all three series; only two are queried. Derived keys are absent from the plan table by design.

## Calculated metrics

A `func:` entry in the same top-level `metrics:` array defines a classic calculated metric (stored selector), used when a classic chart or alert needs arithmetic:

```yaml
metrics:
  - key: func:my.extension.http.response.time.avg    # must match ^func:.+$
    metadata:
      displayName: HTTP Response Time (avg)
      unit: Second                                   # the base metric's unit
    query:
      metricSelector: (my.extension.http.response.time_sum.count:splitBy("dt.entity.technology:instance")) / (my.extension.http.response.time_count:splitBy("dt.entity.technology:instance"))
```

- Only `key`, `metadata`, `query` are allowed; `metricSelector` is required, max 1000 characters.
- Every operand carries an identical `splitBy(...)`; mismatched lists never pair. A bare `splitBy()` drops the entity dimension.
- Added by the screens step per classic chart needing a division; alerts then use the resulting key. The datasource step never authors them and leaves existing ones in place. Keep one `metrics:` block (append, never add a second).

## Dimension keys

- Schema pattern `^[a-z_][a-z0-9_:-]*(\.[a-z_][a-z0-9_:-]*)*$`: lowercase only; a source label `InstanceName` becomes `instance_name`.
- Avoid keys equal to `metric.key`, `value`, `timeframe`, `timestamp`, or starting with `dt.system.`; clashing keys are rewritten with an `orig.` prefix (case-insensitive).
- Every dimension multiplies stored series. Flag unbounded ones (session or request ids, ports, timestamps, free text); aggregate server-side or place the metric in an opt-in feature set.

## Feature sets

A feature set is a named group of metric keys that operators can enable or disable. A metric in no feature set is always reported. Put costly or high-volume metrics in an advanced set; leave must-always-collect metrics in the default set. The default set is expressed by omitting `featureSet` in declarative datasources; see [datasource](datasource.md) for the exact rules.
