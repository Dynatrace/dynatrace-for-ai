# Datasource Step


Writes the datasource block, the top-level `metrics:` metadata and `featureSetsMetadata` into `extension.yaml` (plus module code and `activationSchema.json` for Python). Requires the plan (`### Extension Kind`, `### Datasource`, `### Metrics by Feature Set`, `### Deployment Target`) and a scaffolded project whose `extension.yaml` has no datasource block or `metrics:` yet (a Python scaffold already holds the `python:` block: edit it in place, see [datasource-python](datasource-python.md)). Validation uses the schema bundle (see SKILL.md, Schemas).

## Scope

- Writes exactly three `extension.yaml` blocks: the datasource block, `metrics:`, `featureSetsMetadata`.
- Python additionally writes `{module}/__main__.py`, `extension/activationSchema.json`, `requirements.txt`. Declarative datasources write no other file.
- Never `topology:`, `screens:`, `dashboards:`, `documents:`, `alerts:`, `alertTemplates:`, nor JSON under `extension/dashboards|alerts|documents|screens|openpipeline`. Empty scaffolded directories are not unfinished work.

## Step 1: Parse the plan

Read `### Extension Kind` first.

- `Metadata extension` (`### Datasource` reads `None - metadata extension`): there is no datasource to build. Never derive a `prometheus:` block from the `### Ingest Path` (that describes the collector); no datasource block and no `featureSetsMetadata`, even if the user asks. Metric metadata is the only deliverable, and only when it does not already exist in Dynatrace: it was asked once before this phase. If the user confirmed it exists, write nothing and stop after reporting that this phase does not apply. Otherwise (no, or no answer) write a top-level `metrics:` block with one entry per plan row: `key` verbatim and `metadata.displayName`, `metadata.unit` from the plan's `Display name` and `Unit` columns. Do not tidy keys: downstream artifacts match the literal plan keys. For a `histogram` row write no entry and list the row in the report, because the derived names over OTLP are unconfirmed (`plan-metadata` in `dt-extension-plan`).
- `Datasource extension`: extract datasource type, collection location (LOCAL/REMOTE/BOTH), endpoint/query/driver notes, and one table per feature set with columns `Metric key`, `Display name`, `Unit`, `Type` (`gauge`/`count`/`histogram`), `Dimensions`, `Source`, `Threshold`. The heading above each table is the feature set. `Source` is the collection expression (column, OID, attribute, metric name, WMI property, fetch detail). A `Type evidence` note beneath a table is provenance, not data.

Check every plan key against [metrics](metrics.md) (Keys) and every unit against the Units enum. Do this before writing any block, and put every violation in one question: name the rule and propose a compliant key for each. Once the user confirms, rewrite the key in both the plan table and `extension.yaml`. If the user declines or cannot answer, keep the key as the plan has it, list it under `### Open Questions` of the plan with the rule it breaks, and do not raise it again.

## Step 2: Choose the datasource reference

Prefer a declarative datasource whenever the plan specifies one; Python only when the plan says Python. Read the matching file in full before writing config.

| Plan datasource | Reference | `extension.yaml` key | Schema file in bundle |
|---|---|---|---|
| Prometheus | [datasource-prometheus](datasource-prometheus.md) | `prometheus:` (array of groups) | `prometheus.schema.json` |
| JMX | [datasource-jmx](datasource-jmx.md) | `jmx:` > `groups` > `subgroups` | `jmx.schema.json` |
| PMI | [datasource-pmi](datasource-pmi.md) | `pmi:` > `groups` > `subgroups` | `pmi.schema.json` |
| SNMP | [datasource-snmp](datasource-snmp.md) | `snmp:` / `snmptraps:` | `snmp.schema.json`, `snmptraps.schema.json` |
| SQL | [datasource-sql](datasource-sql.md) | `sql{Engine}:` (one engine key per extension) | `sql.schema.json` (one file for all seven engines) |
| JDBC | [datasource-sql](datasource-sql.md) | `jdbc:` plus driver fields | `jdbc.schema.json` |
| WMI | [datasource-wmi](datasource-wmi.md) | `wmi:` (array of groups) | `wmi.schema.json` |
| Python | [datasource-python](datasource-python.md) | `python:` + module + `activationSchema.json` | `python.schema.json` |

The schema filename is not derived from the YAML key (there is no `sqlPostgres.schema.json`); read the `$ref` in `extension.schema.json` when unsure.

Limits (verified from schemas):

| Type | Groups | Subgroups | Metrics | Dimensions |
|---|---|---|---|---|
| Prometheus | 10 | 10 | 100 | 25 |
| SNMP | 10 | 10 | 100 | 25 (5 per `snmptraps` group) |
| WMI | 10 | 25 | 100 | 25 |
| SQL / JDBC | 20 | 20 | 100 | 25 |
| JMX, PMI | none | none | none | none |

Metric and dimension limits are per group/subgroup.

## Step 3: Metric metadata (all types)

For every `gauge` or `count` plan row, add a top-level `metrics:` entry. Type and dimensions are not set here; they live in the datasource block.

```yaml
metrics:
  - key: my.extension.redis.memory.used      # exactly the plan key
    metadata:
      displayName: Memory used
      description: One-line description.
      unit: Byte                             # must be in the Units enum
```

For each `histogram` plan row write three entries and none for the base key (rules and units in [metrics](metrics.md), Histograms):

| Metadata key | `displayName` convention | `unit` |
|---|---|---|
| `{key}_count` | `{Display name} (Observations)` | `Count` |
| `{key}_sum.count` | `{Display name} (Total)` | the plan row's unit |
| `{key}_bucket.count` | `{Display name} (Buckets)` | `Count` |

Write `_bucket.count` even though bucket ingestion is off by default. The base key appears exactly once in `extension.yaml`, in the datasource block with `type: histogram`; derived keys never go in the datasource block or the Python `featureSets` list.

`func:` calculated metrics (see [metrics](metrics.md), Calculated metrics) are owned by the screens step; leave existing ones, never author them here, never add a second `metrics:` block.

## Step 4: Datasource block

Declarative types (field syntax in the per-type files):

- `metrics[].key` is the plan key. `metrics[].value` is the plan `Source` with the type's prefix (table below). Schemas type `value` as a plain string, so a missing prefix validates and collects nothing.
- `metrics[].type`: `gauge` or `count`; Prometheus also `histogram`; JMX/PMI also `gauge_statcounter`. Never `counter`.
- Dimensions from the plan `Dimensions` column; keys follow [metrics](metrics.md), Dimension keys.
- `droppedDimensions` for the keys on the metric table's `**High-cardinality dimensions:**` line in the plan, and for `le`/`quantile` on explicit `_sum`/`_count` count metrics. Never drop `le` on a `type: histogram` metric.
- Honor the per-type structure rules (array vs `groups`/`subgroups`, engine key, namespace escaping, limits).

| Type | Metric `value` | Dimension `value` |
|---|---|---|
| SQL / JDBC | `col:{column}` | `col:{column}`, `const:`, `var:` |
| SNMP | `oid:{OID}` | `oid:`, `const:`, `var:`, `this:` |
| JMX | `attribute:{attr}` or accessor object | `property:`, `attribute:`, `const:`, `var:` |
| Prometheus | `metric:{name}` | `label:{name}`, `const:`, `var:` |
| WMI | property name, unprefixed | property name, `const:`, `var:` |
| PMI | object `{statisticName, statisticType, valueName}` | `modulepathwildcards`, `const:`, `var:` |

Python: see [datasource-python](datasource-python.md).

### Feature sets

- Declare `featureSet` on the group or subgroup; metrics inherit. Set it on a metric only if it differs from its parent.
- Never write `featureSet: default`: the schema pattern `^(?!default$)` rejects it on groups, subgroups, metrics and `featureSetsMetadata`. The default set is expressed by omitting `featureSet`.
- Exception: the Python `featureSets:` list (inside the `python:` block) names `default` explicitly and requires it with at least one metric.

## Step 5: featureSetsMetadata

One entry per non-default feature set, all datasource types:

```yaml
featureSetsMetadata:
  - id: advanced              # exactly a featureSet declared in the datasource block
    displayName: Advanced metrics    # optional, max 100 chars; without it the UI shows the raw id
    isRecommended: false      # required boolean; plan "(recommended: yes|no)" maps to true|false
    description: Optional, max 1000 chars.
```

These four names are the whole schema (`additionalProperties: false`, `id` and `isRecommended` required). No entry for `default` (`id: default` is rejected; the plan's `(recommended: n/a)` marks it).

## Step 6: Verify

Offline only; do not call a tenant. Set `EXT` to `extension/extension.yaml` and `SCHEMAS` to the schema bundle directory. The checks are in `scripts/check.py` (see SKILL.md, Schemas, for how to run it); each prints the problem and exits 1.

1. Well-formed: `uv run <skill-dir>/scripts/check.py parse EXT`
2. Root keys allowed (root is `additionalProperties: false`; a root-level `featureSets:` belongs inside `python:`): `uv run <skill-dir>/scripts/check.py root-keys EXT SCHEMAS`
3. Consistency: every `gauge`/`count` plan key is in `metrics:` and in the datasource block (or Python `featureSets` plus a `report_metric` call). A `histogram` key is in the datasource block only; `metrics:` holds its three derived keys (`_sum.count` with the base unit, the others `Count`). `func:` entries are expected, not extra.
4. Units: `uv run <skill-dir>/scripts/check.py units EXT SCHEMAS` (see [metrics](metrics.md), Units).
5. Naming: all keys comply with [metrics](metrics.md), Keys (derived and `func:` keys exempt). Corrected keys match the plan table.
6. Feature sets: no default named, and every non-default set has metadata and vice versa: `uv run <skill-dir>/scripts/check.py feature-sets EXT`
7. Scope: no out-of-scope block and no artifact file written: `uv run <skill-dir>/scripts/check.py scope EXT`
8. Python only: the checks at the end of [datasource-python](datasource-python.md).

Claim completion only with this output quiet; parsing or assembling successfully does not check field names.

## Rules

- Metadata extension: no datasource block, ever. A `metrics:` block only when the metric metadata does not already exist in Dynatrace.
- One `metrics:` block; base histogram key only in the datasource block.
- `featureSet: default` and `id: default` are always wrong (Python `featureSets:` list excepted).
- No root-level `featureSets:`.
- Keys, units and prefixes come from the plan and the tables above, never invented. A Prometheus `value` without `metric:` or a dimension without `label:` collects nothing.
- `table:` exists only on SNMP subgroups; never in SQL.
- Each datasource type has its own `type` enum; `counter` is not one.
