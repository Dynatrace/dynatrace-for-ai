# Dashboards: classic


When run as a subagent, follow the phase 6 rules in [SKILL.md](../SKILL.md): edit only the blocks and files this reference's step owns, and where a question is unresolved apply the stated default and report it as an assumption.

Builds the classic overview dashboards (tile JSON in `extension/dashboards/`, registered under `dashboards:`); requires a scaffolded project, a plan (`### Technology`, `### Metrics by Feature Set`, `### Entity Model`, `### Deployment Target`), the datasource/metrics step done, and (for entity names) the `topology:` block. Platform variant: [dashboards-platform](dashboards-platform.md).

## Shared rules (both variants)

- Deployment target `Classic` builds this file's variant, `Platform` the other, `Both` builds both. Neither variant is inline in `extension.yaml`; both are separate files that must be registered explicitly. A document in the wrong directory is registered by nothing.
- Build the **overview** pattern, one dashboard unless the plan warrants more: logo, config link, one count tile per entity type, one table per entity type. If the plan is ambiguous about which metrics get a tile, ask rather than chart everything.
- Only chart metric keys that exist in the plan's metric table (and `extension.yaml` `metrics:`). Metadata extensions have no datasource `metrics:` block: the plan table is the authority; skip the config-link tile (no configuration to link) and take the namespace from the plan's metric key match set.
- Histogram rows: the base key is not queryable (no error, no data). Chart derived keys; spellings, units and the `sum()`-not-`avg()` rule are in [metrics](metrics.md). Derived keys legitimately are not in the plan table.
- Only entities in the plan's `### Entity Model` get tiles.
- This step never creates or edits `metrics:` entries (including `func:`); `git diff extension/extension.yaml` must show only the registration blocks changed.
- Dashboard content has no offline schema: `dt-sdk assemble` and the tenant validate it. Do not invent a schema URL. Only the registration blocks validate against the schema bundle (see SKILL.md, Schemas); the exact key names come from `extension.schema.json`.

## Registration

```yaml
dashboards:
  - path: dashboards/overview.json
```

Path pattern `([\w-]+/)?[\w-]+\.json`. Max **10** classic dashboards. Every file in `extension/dashboards/` must be listed and every listed path must exist.

## Document shape

Classic tiles use Data Explorer metric selectors only; **no DQL**.

```json
{
  "dashboardMetadata": { "name": "My Extension Overview", "shared": true, "owner": "Dynatrace", "tags": ["Overview", "Extension"], "preset": true },
  "tiles": [
    { "name": "Logo", "tileType": "IMAGE", "configured": true,
      "bounds": { "top": 0, "left": 0, "width": 152, "height": 152 }, "tileFilter": {},
      "imageUrl": "/api/v2/extensions/custom:my-extension/1.0.0/assets/logo.png" },
    { "name": "Configure extension", "tileType": "MARKDOWN", "configured": true,
      "bounds": { "top": 0, "left": 152, "width": 1254, "height": 76 }, "tileFilter": {},
      "markdown": "## [Configure extension](/ui/hub/ext/com.my.extension)\n## Navigate to entities: [Instances](ui/entity/list/technology:instance)" },
    { "name": "Instances", "tileType": "DATA_EXPLORER", "configured": true,
      "bounds": { "top": 152, "left": 0, "width": 304, "height": 152 }, "tileFilter": {}, "customName": "Instances",
      "queries": [ { "id": "A", "enabled": true, "timeAggregation": "DEFAULT",
        "metricSelector": "my.extension.heartbeat:splitBy(\"dt.entity.technology:instance\"):auto:splitBy():count" } ],
      "visualConfig": { "type": "SINGLE_VALUE" } },
    { "name": "Instance Overview", "tileType": "DATA_EXPLORER", "configured": true,
      "bounds": { "top": 304, "left": 0, "width": 1254, "height": 304 }, "tileFilter": {}, "customName": "Instance Overview",
      "queries": [
        { "id": "A", "metric": "my.extension.connected.clients", "spaceAggregation": "AVG", "timeAggregation": "DEFAULT",
          "splitBy": ["dt.entity.technology:instance"], "enabled": true },
        { "id": "B", "metric": "my.extension.requests", "spaceAggregation": "SUM", "timeAggregation": "DEFAULT",
          "splitBy": ["dt.entity.technology:instance"], "enabled": true } ],
      "visualConfig": { "type": "TABLE" } }
  ]
}
```

| Field | Rule |
|---|---|
| top level | `dashboardMetadata` + `tiles` **array**. No `metadata` block (`configurationVersions`/`clusterVersion` is tenant-export boilerplate) |
| `dashboardMetadata` | `name`, `shared`, `owner`, `tags` (include an `Overview` tag), `preset: true` |
| tile | `name`, `tileType` (`IMAGE` / `MARKDOWN` / `DATA_EXPLORER`), `configured: true`, `bounds`, `tileFilter` (`{}` unless filtering) on every tile |
| `bounds` | `top`/`left`/`width`/`height`, all multiples of **38** (grid unit; 76 is two units). Useful widths: 152 (4 units), 304 (8), 1254 (33, full width); `height: 38` is a banner |
| `DATA_EXPLORER` | `customName`, `queries[]`, `visualConfig.type` = `SINGLE_VALUE` (counts) / `TABLE` (per-entity) / `GRAPH_CHART` |

Logo: `imageUrl` (bundled asset path `/api/v2/extensions/custom:{name}/{version}/assets/logo.png`) or `image` (`data:image/png;base64,...`). The keys are not interchangeable (wrong one renders nothing). With `imageUrl`, `assets/logo.png` must exist, otherwise use `image` or report the blank tile.

Config link: `[Configure extension](/ui/hub/ext/com.{vendor}.{tech})` (configuration id from `### Technology`). Never emit the legacy `#settings/extensionsmonitoring` anchor. Entity links: `ui/entity/list/{technology}:{entity_type}`.

## Queries

A `queries[]` entry is **either** structured (`id`, `metric`, `spaceAggregation`, `timeAggregation`, `splitBy`, optional `filterBy`, `enabled`) **or** selector (`id`, `metricSelector`, `timeAggregation`, `enabled`); never mix (no `spaceAggregation`/`splitBy`/`metric` next to `metricSelector`). Use the selector form for entity counts, `func:` keys, arithmetic.

**`spaceAggregation` follows the plan's Type column** (not a house default):

| Type | `spaceAggregation` |
|---|---|
| `gauge` | `AVG` (`MAX` for saturation/headroom) |
| `count` | `SUM` |
| histogram `_count`, `_sum.count` | `SUM` |

**`splitBy`** takes the entity dimension `dt.entity.{technology}:{entity_type}` (type name from the `topology:` block), not the raw metric dimension: only the entity dimension resolves names and links rows to entity pages. Raw dimensions only as additional elements for a sub-breakdown (`["dt.entity.goldengate:process", "trail_name"]`).

**Entity count tile** (`SINGLE_VALUE`, selector form; any metric every instance reports works, it counts series):

```
{identifying metric}:splitBy("dt.entity.{technology}:{entity_type}"):auto:splitBy():count
```

Never `spaceAggregation: COUNT` (counts data points, not entities).

**Default selector aggregation is `AVG`.** An unsplit `count`-typed key reports a per-entity average that looks like a total. Append `:sum` to every operand for fleet-wide totals, e.g. `(m.hits:sum) / ((m.hits:sum) + (m.misses:sum))`. In arithmetic, all operands need identical `splitBy()` lists (including all-empty) or series do not pair and the tile is empty.

## Calculated metrics (`func:`)

An inline expression has no metadata, so the tile label is the raw expression and it has no unit. Fix: a `metrics:` entry with a `func:` key, `metadata.displayName`/`unit`, and `query.metricSelector`, written by the datasource/screens steps, **not here**:

```yaml
metrics:
  - key: func:my.extension.http.response.time.avg
    metadata: { displayName: HTTP Response Time (avg), unit: Second }
    query:
      metricSelector: (my.extension.http.response.time_sum.count:splitBy("dt.entity.technology:instance")) / (my.extension.http.response.time_count:splitBy("dt.entity.technology:instance"))
```

- Before writing a tile needing arithmetic (histogram average, ratio), read `metrics:` for a `func:` entry computing it. If present, use its key in the selector (transformations may be appended): `func:{base key}.avg:splitBy()` (bare `:splitBy()` needs no `:sum` as the division is already done). A `func:` key is valid even though absent from the plan table.
- If absent, write the inline expression (histogram average: `({key}_sum.count:splitBy():sum) / ({key}_count:splitBy():sum)`) and **tell the user** the tile shows a raw expression until a `func:` metric is added. Do not add one.
- `func:` is classic-only; platform DQL does its own arithmetic. On `Both`, classic tiles use the `func:` key and platform tiles keep DQL division.
- Histogram derived keys: `_bucket.count` only when the plan records bucket ingestion enabled, always `splitBy("le")` (`quantile` for a summary).

## Checks

```bash
uv run <skill-dir>/scripts/check.py parse 'extension/dashboards/*.json'
```

- Every `metric`/selector key passes the shared rules above; no bare histogram base key.
- Every `func:` key referenced exists in `metrics:` with that exact key.
- `dashboards:` list equals the files in `extension/dashboards/`.
- All `bounds` values are multiples of 38; every tile has `tileFilter`; no `metadata` block.
- `spaceAggregation` matches the Type column; no `COUNT` on `SINGLE_VALUE`; no raw dimension as first `splitBy` element of a table/chart.
- Logo asset exists if `imageUrl` points at `assets/`.
