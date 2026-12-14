# Screens: classic (`screens:` in extension.yaml)


When run as a subagent, follow the phase 6 rules in [SKILL.md](../SKILL.md): edit only the blocks and files this reference's step owns, and where a question is unresolved apply the stated default and report it as an assumption.

Builds Unified Analysis entity screens for classic topology entity types. Prerequisites: the plan's `### Metrics by Feature Set` and `### Deployment Target`, and the `topology:` block in `extension.yaml` (entity types must already exist; screens bind to them). Platform screens: [screens-platform](screens-platform.md).

## Shared inputs and routing

- Deployment target decides what to build: `Classic` -> this file; `Platform` -> screens-platform; `Both` -> both variants, each obeying its own rules. Never drop one variant because of `minDynatraceVersion`.
- Metric keys, display names, units, types and dimensions come from the plan's metric tables; the feature-set heading groups charts into cards/tabs (in a metadata extension the subheadings are layout groups only).
- Read the `Type` column. A `histogram` row is one row that becomes three series; its base key is not queryable (see Histogram metrics below; key spellings, units and `le` rules are in [metrics](metrics.md)).
- Relationships to other entity types (own or built-in such as `HOST`, `PROCESS`) drive related-entity cards and injections.
- Validate against the `screen.*` files of the schema bundle (see SKILL.md, Schemas): `screen.list.settings`, `screen.details.settings`, `screen.card.charts`, `screen.card.entities.list`, `screen.card.properties`, `screen.details.injections`, `screen.list.injections`. These differ from the four platform screen-document schemas.

## Structure

`layout.cards` holds references only (type + key). Card content lives in top-level arrays of the same screen entry, matched by `key`.

```yaml
screens:
  - entityType: "technology:instance"
    listSettings: {...}          # list view
    detailsSettings: {...}       # detail page
    chartsCards: [...]           # CHART_GROUP content
    entitiesListCards: [...]     # ENTITIES_LIST content
    propertiesCard: {properties: [...]}
    detailsInjections: [...]     # cards injected INTO this type's detail page
    listInjections: [...]
```

## listSettings

```yaml
listSettings:
  staticContent:
    showGlobalFilter: true
    header: {title: "Instances", description: "All monitored instances"}
    breadcrumbs: [{type: NOOP, displayName: "Technology"}]
  layout:
    autoGenerate: false
    cards:
      - {type: ENTITIES_LIST, key: all_instances}
```

List-layout card types: `ENTITIES_LIST`, `MESSAGE`, `INJECTIONS`, `BREAK_LINE`. Never `CHART_GROUP` here (charts belong in `detailsSettings`; `CHART_GROUP` is legal only in `listInjections`).

## detailsSettings

```yaml
detailsSettings:
  staticContent:
    showProblems: true
    showProperties: true
    showTags: true
    showGlobalFilter: true
    showAddTag: true
    breadcrumbs: [{type: ENTITY_LIST_REF, entityType: "technology:instance"}]
  layout:
    autoGenerate: false
    cards:
      - {type: CHART_GROUP, key: performance_charts, width: FULL_SIZE}
      - {type: ENTITIES_LIST, key: related_clusters, width: HALF_SIZE}
      - {type: LOGS, key: logs}
      - {type: INJECTIONS}
```

Details card types: `CHART_GROUP`, `ENTITIES_LIST`, `EVENTS`, `LOGS`, `MESSAGE`, `METRIC_TABLE`, `INJECTIONS`, `BREAK_LINE`, `HEALTH_CARD`, `CARD_GROUP`, `DQL_TABLE`, `CUSTOM`. Always include `type: INJECTIONS` (no key): the placeholder where other entity types' injected cards render.

## chartsCards

Required per entry: `key`, `numberOfVisibleCharts`, `mode` (`NORMAL` or `STATIC`). Chart `visualizationType`: `GRAPH_CHART`, `PIE_CHART`, `SINGLE_VALUE`.

```yaml
chartsCards:
  - key: performance_charts
    displayName: "Performance"
    mode: NORMAL
    numberOfVisibleCharts: 4
    charts:
      - displayName: "Connected Clients"
        visualizationType: GRAPH_CHART
        graphChartConfig:
          metrics:
            - metricSelector: "my.extension.connected.clients:splitBy()"
      - displayName: "Hit Rate"
        visualizationType: SINGLE_VALUE
        singleValueConfig:
          metric:
            metricSelector: "my.extension.hit.rate:splitBy():last()"
```

A `metricSelector` names a key plus transformations; it never contains an arithmetic operator or `setUnit(`.

## entitiesListCards

Required: `key`, `pageSize`, `displayCharts`, `enableDetailsExpandability` (lets users expand a row to see its charts), `numberOfVisibleCharts`, `displayIcons`. Optional: `entitiesLimit`; `charts` (same shape as above, per-metric `visualization: {themeColor, seriesType}`); `columns` (entries `type: ATTRIBUTE | RELATION | CUSTOM` with `attribute: {key, displayName}` or matching sub-object).

- Self-listing card (the screen's own type, used in `listSettings`): omit `entitySelectorTemplate`; the type is inferred.
- Related-entity card (other type, used in `detailsSettings`): include `entitySelectorTemplate` with `$(entityConditions)` (replaced at runtime by the current entity).

```yaml
entitiesListCards:
  - key: related_clusters
    displayName: "Cluster"
    entitySelectorTemplate: "type(technology:cluster),toRelationships.runsOnOf($(entityConditions))"
    pageSize: 5
    displayCharts: false
    enableDetailsExpandability: false
    numberOfVisibleCharts: 0
    displayIcons: true
```

## propertiesCard

Property `type`: `ATTRIBUTE`, `RELATION` (`relation: {entitySelectorTemplate, displayName}`), `DQL`. `importantProperty: true` shows the attribute under the entity name (use for 1-2 identifying properties).

```yaml
propertiesCard:
  properties:
    - type: ATTRIBUTE
      attribute: {key: version, displayName: "Version"}
      importantProperty: true
```

## Injections

Declared on the entity type being injected INTO; they reference card keys whose content is defined in the injecting extension's own `chartsCards` / `entitiesListCards`.

```yaml
detailsInjections:
  - {type: ENTITIES_LIST, key: my_ext_instances_on_cluster, width: FULL_SIZE}
listInjections:
  - {type: CHART_GROUP, key: my_ext_instance_summary}
```

- `detailsInjections` types: `CHART_GROUP`, `ENTITIES_LIST`, `EVENTS`, `LOGS`, `MESSAGE`, `HEALTH_CARD`, `CARD_GROUP`, `METRIC_TABLE`, `DQL_TABLE`, `CUSTOM`.
- `listInjections` types: `CHART_GROUP`, `ENTITIES_LIST`, `MESSAGE`, `METRIC_TABLE`.
- If the injection target is ambiguous, ask rather than invent one.

## Histogram metrics in `metricSelector`

Derived keys, units, `sum`-not-`avg` and `le` rules: [metrics](metrics.md#histograms). Selectors: `<key>_count:splitBy()` (count), `<key>_sum.count:splitBy()` (total), `<key>_bucket.count:splitBy("le")` (`"quantile"` for a summary). Chart buckets only when the plan says bucket ingestion is enabled and a distribution was asked for. The average is a `func:` metric (below), never inline.

## Calculated metrics (`func:`)

A chart's series name and unit come from metric metadata. An inline expression has none, so it renders as the raw expression with no unit (`:setUnit()` does not fix the label). Any arithmetic between two or more metrics (sum / count, used / total, percent) is declared once as a `func:` metric in the top-level `metrics:` block and the chart names that key. Declaring it is part of the screens phase; it is also the only way to alert on a ratio. Entry schema and `splitBy` invariants: [metrics](metrics.md#calculated-metrics). Screen-specific points:

- Name it `func:{base key}.{operation}` (`.avg`, `.percent`, `.total`, `.used`); `metadata.displayName` and `metadata.unit` are required (unit of an average over a histogram is the base unit, not `Count`).
- The `func:` key is not in the plan table; that is expected. Operands are plan keys or histogram-derived keys.
- Append to the existing `metrics:` block (never a second one), next to the operand entries. A metadata extension may have a `metrics:` block holding only `func:` entries.
- Usable in `chartsCards`, `entitiesListCards` charts, `METRIC_TABLE` cards and classic alert `metricId`. Platform screens never reference `func:` keys; they divide in DQL ([screens-platform](screens-platform.md)).
- No bare `splitBy()` inside the stored query (it drops the entity dimension); put it at the use site.

```yaml
metrics:
  - key: func:vllm.request.e2e_latency.avg
    metadata: {displayName: End-to-end request latency (avg), unit: Second}
    query:
      metricSelector: (vllm.request.e2e_latency_sum.count:splitBy("dt.entity.vllm:engine")) / (vllm.request.e2e_latency_count:splitBy("dt.entity.vllm:engine"))
```

```yaml
- metricSelector: "func:vllm.request.e2e_latency.avg:splitBy()"   # chart use; transformations allowed
```

## Rules

- `layout.cards` holds references only; every referenced key has a matching card definition.
- `listSettings` has no `CHART_GROUP`; `detailsSettings` has `INJECTIONS`.
- Self-listing `entitiesListCards` omit `entitySelectorTemplate`; related-entity cards include it with `$(entityConditions)`.
- No arithmetic operator or `setUnit(` in any `metricSelector`.
- Every chart metric key is a plan key, a histogram-derived key, or a declared `func:` key; never a bare histogram base key.
- Entity types match the `topology:` block character for character.
- Verify: validate `extension.yaml` against the schema bundle (see SKILL.md, Schemas); exactly one top-level `metrics:` key; identical `splitBy` lists across `func:` operands; with a tenant, confirm each selector returns data and run the [histogram probes](screens-platform.md#histogram-probes).
