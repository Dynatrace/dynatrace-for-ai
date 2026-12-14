# Topology: classic


Builds the entity types and relationships of an extension. Prerequisites: a plan with `### Entity Model`, `### Metrics by Feature Set`, `### Technology`, `### Deployment Target`; `extension/extension.yaml` scaffolded; for datasource extensions the `metrics:` block already written (metadata extensions have none). This file also holds the rules shared by both targets; [topology-platform.md](topology-platform.md) covers OpenPipeline.

## Deployment target and shared rules

- `Classic` builds the `topology:` block in `extension.yaml`; `Platform` builds OpenPipeline files only; `Both` builds both. The plan decides, never `minDynatraceVersion`. Dropping the classic half of `Both` breaks every classic screen, dashboard tile and alert that binds to `technology:entity_type` names.
- A `topology:` block placed in `extension/openpipeline/` creates nothing. `topology-entity`, `topology-relation` and `dataExtraction` are not processor types.
- Build exactly the entities and relationships in the plan tables. An extra metric dimension is a breakdown, not an entity. An empty relationship table means zero relationships. Ambiguous id patterns or relationships: ask. No `### Entity Model`: stop and re-run planning.
- Screens, dashboards and alerts bind to the identifiers created here; keep them identical across steps. On `Both`, use the same technology token in both variants (`f5:device` and `F5_DEVICE`).
- Schemas (schema bundle, see SKILL.md, Schemas): classic `topology.schema.json` -> `generic.types.schema.json`, `generic.relationships.schema.json`; OpenPipeline `openpipeline.pipeline.schema.json`, `openpipeline.source.schema.json`.

## Types

```yaml
topology:
  types:
    - name: "technology:entity_type"       # exactly two lowercase segments
      displayName: "Display Name"
      enabled: true                         # default true
      rules:
        - idPattern: "{instance_id}"
          instanceNamePattern: "{instance_name}"
          iconPattern: "redis"              # optional Barista icon id
          sources:
            - sourceType: Metrics
              condition: $prefix(my.extension.)
          requiredDimensions:
            - key: instance_id
          attributes:
            - key: host
              displayName: "Host"
              pattern: "{host}"
  relationships: []                         # only if the plan lists any
```

| Field | Req | Notes |
|---|---|---|
| `types[].name` | yes | `technology:entity_type`, two lowercase colon-separated segments (`solace:message_vpn`). No `custom:` prefix (that namespace belongs to the extension `name:`), no third segment. Must be unique in the tenant |
| `displayName` | yes | Human readable |
| `rules` | yes | Evaluated in order, first match wins |
| `idPattern` | yes | At least one `{dimension}`; use every plan id dimension joined with `_` (`{db_instance}_{db_host}`). Must uniquely identify an instance; the id is permanent |
| `instanceNamePattern` | no | Singular `instance` (not `instancesNamePattern`) |
| `iconPattern` | no | Omit unless the plan names an icon; an invalid id fails upload |
| `sources` | yes | 1-10 entries |
| `requiredDimensions` | no | Narrows evaluation without entering the id |
| `attributes` | no | `key`, `displayName`, `pattern`; map each plan attribute dimension. The `key` has its own rules (below) |
| `role` | no | For several entities of one type from one ingest line |

**Attribute `key` rules.** Letters, digits and underscores only, starting with a letter, 3 to 20 characters, or the tenant rejects the entity type on upload (`Size must be between 3 and 20`; `Attribute key must start with a letter and can only contain alpha-numerical characters and underscores`). A key is not the dimension name it reads: `key: k8s_node_name` with `pattern: "{k8s.node.name}"`. The schema check does not catch this, and classic screens refer to the same key, so rename it there too.

### Sources

`sourceType`: `Metrics`, `Logs`, `Spans`, `Events`, `Business Events` (relationships also `Entities`).

- `Metrics` `condition`: `$prefix(...)`, `$eq(...)`, `$suffix(...)`, `$contains(...)`, `$not(expr)`, `$and(expr, ...)`, `$or(expr, ...)`. Use `$prefix(...)` over the longest prefix common to all of the entity's metrics and to nothing else (`$prefix(kong.node.)`, not `$prefix(kong.)` which captures service metrics, and not the full key which leaves the other metrics unattached).
- Metadata extensions: take the prefix from the plan's "Metric key match set" note, not the technology name. A `not determinable` note stops the run at the plan pre-flight ([SKILL.md](../SKILL.md#plan-pre-flight)). If the note lists explicit keys, condition on the identifying metric key.
- `Logs` and `Events` carry no `condition`. For `Logs`, `requiredDimensions` scopes which logs attach and must contain the attributes the `idPattern` is built from.

## Relationships

```yaml
relationships:
  - typeOfRelation: RUNS_ON
    fromType: "technology:instance"
    toType: "technology:cluster"
    sources:
      - sourceType: Metrics
        condition: $prefix(my.extension.metric.)
```

Fields: `typeOfRelation`, `fromType`, `toType`, `sources` (required); `fromRole`, `toRole`, `enabled` (optional; roles for same-type relationships). `fromType`/`toType`/`typeOfRelation` are siblings of `sources`.

- `typeOfRelation` is closed: `INSTANCE_OF`, `RUNS_ON`, `CHILD_OF`, `CALLS`, `PART_OF`, `SAME_AS`. Map a plan value outside the set to the closest legal one and state the mapping, or ask.
- A metric-sourced relationship resolves only if a single metric carries the id dimensions of both endpoints. Condition the source on that metric. If none qualifies, still emit the plan's row, report the defect and the dimension that would fix it; never invent a dimension.
- `mappingRules` is required on `sourceType: Entities` relationships and invalid on every other source type.

### Host / process relationships (local vs remote)

Relating to built-in `host` / `process_group_instance` (lowercase type names) depends on where the extension runs.

- Local (OneAgent): host and process-group context is stamped on every datapoint, so `sourceType: Metrics` suffices:

```yaml
- sources: [{sourceType: Metrics, condition: $prefix(my.extension.metric.)}]
  fromType: technology:entity_type
  toType: host
  typeOfRelation: RUNS_ON
```

- Remote (ActiveGate): no host context on datapoints. Use `sourceType: Entities` with `mappingRules` joining a shared property: `ipAddress`, or `dt.ip_addresses` plus `dt.listen_ports`. A hostname is not host context and resolves nothing.

```yaml
- sources:
    - sourceType: Entities
      mappingRules:
        - sourceProperty: ipAddress
          sourceTransformation: To lower case
          destinationProperty: ipAddress
          destinationTransformation: To lower case
  fromType: technology:entity_type
  toType: host
  typeOfRelation: RUNS_ON
```

Each mapping rule needs all four fields. Transformations are exactly `Leave text as-is`, `To upper case`, `To lower case`. For `process_group_instance` use `SAME_AS` with two rules (`dt.ip_addresses`, `dt.listen_ports`). If the entity has none of `ipAddress`, `dt.ip_addresses`, `dt.listen_ports`, stop and tell the user the datasource must emit an IP or listen-port dimension exposed as an entity attribute.

## sourceEntityType on metric metadata

For each metric in `metrics:`, set `sourceEntityType` in its metadata to the classic entity type it produces; otherwise its data is not shown when the entity type is in a management zone. Ask if unclear.

## Verification

1. `uv run <skill-dir>/scripts/check.py parse extension/extension.yaml`
2. Validate the `topology:` block against the schemas above. If no schema bundle could be obtained, say which checks did not run.
3. Variant on disk matches `### Deployment Target`.
4. Every metric key and dimension used exists in the plan table and in `extension.yaml` (plan table only when there is no `metrics:` block; say which case applies).
5. Entity set equals the plan's entity table; every `name` is `technology:entity_type`; every `idPattern` has a `{dimension}`; field is `instanceNamePattern`; every `typeOfRelation` is one of six; `mappingRules` only on `Entities`; identifiers match screens/alerts.

## Rules

- No `custom:` in type names; no `mappingRules` on `Metrics` sources; no hostname joins; no `$prefix` broad enough to capture another entity's metrics.
- `Logs` sources have no `condition`.
- A `topology:` key lives only in `extension.yaml`.
