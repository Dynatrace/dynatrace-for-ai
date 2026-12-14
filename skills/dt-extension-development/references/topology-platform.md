# Topology: platform (OpenPipeline)


Builds Smartscape nodes and edges as `*.pipeline.json` plus `*.source.json` in `extension/openpipeline/`, registered in `extension.yaml`. Prerequisites: the plan sections and shared rules listed in [topology-classic.md](topology-classic.md) (deployment target, build exactly the plan's entities, schemas); `extension/openpipeline/` exists (create it if missing).

Platform means OpenPipeline files only; do not also emit a classic `topology:` block (on `Both`, build both).

## Files

| File | Required top-level keys |
|---|---|
| `{name}.pipeline.json` | `customId`, `displayName`, `smartscapeNodeExtraction`, `smartscapeEdgeExtraction`; optional `processing`, `metricExtraction`, `davis` |
| `{name}.source.json` | `displayName`, `sourceType`, `source`, `staticRouting`. **Conditional**: see [When the source file applies](#when-the-source-file-applies) |

Every stage holds `processors[]`; each processor has `id`, `type`, `matcher` (DQL), `description`, optional `sampleData`, plus the per-type object. Types: `dql`, `valueMetric`, `counterMetric`, `davis`, `smartscapeNode`, `smartscapeEdge`. There is no `enabled` property on a processor (`additionalProperties: false`); strip it from tenant exports.

## When the source file applies

A `*.source.json` of `sourceType: extension` routes the records **this extension produces** into its pipeline. That holds for every datasource extension (declarative, Python). It does not hold for a metadata extension whose data arrives another way (ActiveGate Prometheus scrape, collector, OTLP ingest API, Kubernetes integration): those records are never tagged as coming from this extension, so a source file matches nothing and no entity forms. Decide from the plan's `### Ingest Path` (`### Datasource` for a datasource extension):

| The plan says | Source file | Register in `extension.yaml` |
|---|---|---|
| The extension collects the data itself | Write `{name}.source.json` | `openpipeline.pipelines` **and** `openpipeline.sources` |
| Metadata extension, data ingested by something the extension does not own | **Omit** (default, unconfirmed) | `openpipeline.pipelines` only |

When you omit it, say so in the report and add a prerequisite to the plan's `### Ingest Path` and the PR description: **the tenant must route the ingested series into this pipeline (a dynamic route or an ingest-source rule), or no entity forms and every Platform screen, inventory and alert built on those entities stays empty.** That looks like a broken extension, so write it where the reviewer reads it. If the ingest owner is unknown, ask. Label the omission **unconfirmed** and give the way back: if entities do not form once the series are routed, add `{name}.source.json` and the `openpipeline.sources` entry. When a tenant already holds the series, check that entities exist (a `smartscapeNodes` query for the node type) before calling the topology done. The rule comes from three scraped metadata extensions upgraded to the latest Dynatrace and one shipped extension with pipelines and no source file; confirm it with the OpenPipeline owners before treating it as final.

## Source file

```json
{
  "metadataList": [],
  "displayName": "{Extension display name}",
  "sourceType": "extension",
  "source": "{Extension id}",
  "enabled": true,
  "staticRouting": {
    "pipelineType": "custom",
    "pipelineId": "{pipeline customId}"
  }
}
```

- `staticRouting.pipelineType` must be `"custom"` or the source is silently not imported. It sits inside `staticRouting`. `pipelineId` equals the pipeline's `customId`. Do not set `defaultBucket` unless instructed.
- Known schema divergence: `openpipeline.source.schema.json` (checked at 1.345.0) is `additionalProperties: false` and declares only `defaultBucket`, `displayName`, `processing`, `staticRouting` (with only `pipelineId`). So `metadataList`, `sourceType`, `source`, `enabled` and `staticRouting.pipelineType` validate as errors offline; so does `strategy: startsWith` on the `primary_tags.` entry in the pipeline schema. Emit them anyway and expect the warnings; never delete keys to satisfy the validator.

## Registration in extension.yaml

Top-level `openpipeline:` key (not under `documents:`), paths relative to `extension/`:

```yaml
openpipeline:
  pipelines:
    - displayName: "My Extension Metrics"
      pipelinePath: openpipeline/metrics.pipeline.json
      configScope: metrics
  sources:
    - displayName: "My Extension Metrics Source"
      sourcePath: openpipeline/metrics.source.json
      configScope: metrics
```

All three fields are required on every entry; the path key is `pipelinePath` for pipelines and `sourcePath` for sources (a bare `path:` fails twice). `configScope`: `logs`, `metrics`, `spans`. Max 50 entries per list; paths must end `.pipeline.json` / `.source.json`.

## Node types

UPPER_SNAKE_CASE, qualified by technology so unique in the tenant (`VARNISH_CACHE`, `GOLDENGATE_SERVICE_MANAGER`). Never an `EXT_` prefix, `CUSTOM_` prefix, or the classic colon form, whatever the extension `name:` is. Built-in types such as `HOST` are referenced by literal name. Use the identical value in node processors, edge processors and screens.

## Node processor (`smartscapeNode`)

One per plan entity. Fields: `nodeType`, `nodeIdFieldName`, `idComponents`, `extractNode`, `nodeName`, `fieldsToExtract`, optional `staticEdgesToExtract`.

- `nodeIdFieldName` names the field the computed id is written to. With more than one `idComponent`, use `dt.smartscape.{nodetype_lowercased}`, and reuse the identical string on every processor and edge endpoint referring to the node.
- `nodeName` types: `{"type":"constant","constant":"..."}`, `{"type":"field","field":{"sourceFieldName":"...","defaultValue":"..."}}`, `{"type":"multiValueConstant","multiValueConstant":["..."]}`. There is no template form: a composite instance name (`{a}/{b}`) needs a `processing` `dql` stage (`fieldsAdd display_name = concat(a, "/", b)`) and `nodeName` then sources that field.
- `processing` is optional; add it only to transform/enrich dimensions before extraction, with a narrow matcher.
- **A metrics `dql` processor may not read `dt.entity.*` fields.** The tenant rejects the whole pipeline on upload (`It is not allowed to access field 'dt.entity.kubernetes_cluster' from within the query`) and the schema check does not catch it. Build names from other dimensions (for example `k8s.cluster.name`) with a fixed-text fallback. `dt.entity.*` is still allowed as `referencedFieldName` and in `idComponents` of the node processor (not DQL). Scan every `dql.script` for `dt.entity.` before finishing.
- `staticEdgesToExtract[]` (`edgeType` lowercase, `targetType`, `targetIdFieldName`) creates edges from this node at extraction time. Prefer it over a separate edge processor when the target id is on the same record (avoids extra upserts).

### Metric-sourced extraction

Matcher targets the single identifying metric: `matchesValue(metric.key, "key")` (double quotes, `\"` in JSON; single quotes are invalid). Never a `matchesPhrase` prefix (excess upserts); that limit applies to `extractNode: true` nodes and edge processors, not to `processing`, `metricExtraction`, log-sourced matchers or `extractNode: false`.

**Only metrics the matcher selects carry the `dt.smartscape.*` dimension.** A metric from the same extension that no processor selects has that dimension null: screens, `toSmartscapeId($(entityId))` filters and dashboard `getNodeName()` links built on it return empty values or no rows, with no error. Every metric a screen or dashboard groups by the node needs an attach processor (`extractNode: false`, wildcard matcher, below). Check: ``timeseries x=avg(`{metric}`), by:{`dt.smartscape.{node}`}`` must return non-null ids for each metric.

`fieldsToExtract` must include the mandatory cloud/tagging block in every metric-sourced extraction, on-prem or not: 13 `fieldName`/`referencedFieldName` pairs (identical names) plus a last entry `{"referencedFieldName": "primary_tags.", "strategy": "startsWith"}` (trailing dot, no `fieldName`). Only the trailing position of `primary_tags.` is load-bearing; the entity's own attribute fields may precede the block.

Pairs: `dt.security_context`, `dt.cost.costcenter`, `dt.cost.product`, `aws.account.id`, `aws.region`, `azure.location`, `azure.resource.group`, `azure.subscription`, `dt.host_group.id`, `gcp.project.id`, `gcp.region`, `k8s.cluster.name`, `k8s.namespace.name`.

```json
{
  "id": "extract_instance",
  "type": "smartscapeNode",
  "matcher": "matchesValue(metric.key, \"my.extension.heartbeat\")",
  "description": "Extract instance node",
  "smartscapeNode": {
    "nodeType": "TECHNOLOGY_INSTANCE",
    "nodeIdFieldName": "instance_id",
    "idComponents": [{ "idComponent": "instance", "referencedFieldName": "instance_id" }],
    "extractNode": true,
    "nodeName": { "type": "field", "field": { "sourceFieldName": "display_name", "defaultValue": "unknown" } },
    "fieldsToExtract": [
      { "fieldName": "host", "referencedFieldName": "host" },
      { "fieldName": "dt.security_context", "referencedFieldName": "dt.security_context" },
      "... the other 12 pairs ...",
      { "referencedFieldName": "primary_tags.", "strategy": "startsWith" }
    ]
  }
}
```

(The `"... 12 pairs ..."` line is a placeholder; the real file contains all entries as objects.)

### Log-sourced extraction

No metric key exists. The matcher is a DQL expression over log attributes: `dt.extension.name == "{extension id}"` plus attributes scoping the records and `isNotNull(...)` on the id fields. Do not invent a heartbeat metric. The cloud/tagging block is optional and normally omitted: those fields are stamped on metric ingest, absent from logs, and extracting them writes nulls over the properties the metric processor set on the same node.

```json
{
  "id": "TECHNOLOGY_INSTANCE_logs_extraction",
  "type": "smartscapeNode",
  "matcher": "dt.extension.name == \"com.dynatrace.extension.my-extension\" and isNotNull(server_name) and isNotNull(device.address)",
  "description": "Extract node from logs",
  "smartscapeNode": {
    "nodeType": "TECHNOLOGY_INSTANCE",
    "nodeIdFieldName": "dt.smartscape.technology_instance",
    "idComponents": [
      { "idComponent": "server_name", "referencedFieldName": "server_name" },
      { "idComponent": "device.address", "referencedFieldName": "device.address" }
    ],
    "extractNode": true,
    "nodeName": { "type": "field", "field": { "sourceFieldName": "server_name", "defaultValue": "unknown" } }
  }
}
```

### Attaching metrics or logs to an existing node (`extractNode: false`)

Same shape, but no node is created. For metrics the matcher must cover every metric that should attach, with a wildcard: `matchesValue(metric.key, "my.topic.*")`; narrowing to one key leaves the rest unattached. For logs use the `dt.extension.name` DQL matcher plus attributes that scope the logs; the cloud/tagging block is optional here too.

## Edge processor (`smartscapeEdge`)

One per plan relationship, only when a static edge cannot be declared on the node processor. `edgeType` is the plan's type lowercased; `sourceType`/`targetType` must match declared `nodeType` values; id fields must be dimensions of the metric the matcher selects. Matcher follows the single-key rule.

```json
{
  "id": "extract_instance_to_cluster_edge",
  "type": "smartscapeEdge",
  "matcher": "matchesValue(metric.key, \"my.extension.heartbeat\")",
  "description": "Link instance to cluster",
  "smartscapeEdge": {
    "sourceType": "TECHNOLOGY_INSTANCE",
    "sourceIdFieldName": "instance_id",
    "edgeType": "runs_on",
    "targetType": "TECHNOLOGY_CLUSTER",
    "targetIdFieldName": "cluster_name"
  }
}
```

## Host relationship (OneAgent vs ActiveGate)

- Local (OneAgent): the agent stamps `dt.smartscape.host` (plus `host.name`, `dt.host_group.id`, cloud and `k8s.*` fields) on every datapoint. Emit a `staticEdgesToExtract` `runs_on` edge with `targetType: "HOST"`, `targetIdFieldName: "dt.smartscape.host"` on every extracted node, even when the plan's relationship table is empty (deployment plumbing, not a modelled relationship). `dt.smartscape.host` may also be an `idComponent` to scope identity per host.
- Remote (ActiveGate): the field is absent; do not emit the edge.
- Never use `dt.smartscape.host` as an `idComponent`, and never emit the host edge, when the extension has a remote activation (`python.activation.remote`, or both). Datapoints from a remote run lack the field, the node id cannot be built and no node is extracted, with no error. A node pipeline for a Both extension carries only identity from dimensions the extension itself reports.

## Complete pipeline skeleton

```json
{
  "customId": "my-extension-metrics-pipeline",
  "displayName": "My Extension Metrics",
  "processing": { "processors": [ { "id": "compute_display_name", "type": "dql",
      "matcher": "matchesPhrase(metric.key, \"my.extension.\")", "description": "Add display name",
      "dql": { "script": "fieldsAdd display_name = instance_id" } } ] },
  "smartscapeNodeExtraction": { "processors": [ /* metric node processor above */ ] },
  "smartscapeEdgeExtraction": { "processors": [ /* edge processors, or empty */ ] },
  "metricExtraction": { "processors": [] }
}
```

`customId` and processor `id` values are permanent after upload. A log pipeline has the same envelope with log-sourced node processors.

## Verification

0. `openpipeline/` is `extension/openpipeline/`, never the project root. Only `extension/` is zipped; a root-level folder is silently dropped and the tenant rejects the upload with empty details. `bundle.py check` fails when a registered `pipelinePath` or `sourcePath` is not inside the built bundle.
1. Every `*.json` parses: `uv run <skill-dir>/scripts/check.py parse 'extension/openpipeline/*.json'`
2. Validate against the two OpenPipeline schemas with `scripts/validate.py` (see SKILL.md, Schemas; expect the known divergences above). If no schema bundle was available, say which checks did not run.
3. Every `*.pipeline.json` has `smartscapeNodeExtraction`; each `*.source.json` (when the extension has one) is its own file with `pipelineType: "custom"` and matching `pipelineId`; `extension.yaml` has the `openpipeline:` block; no classic `topology:` block on `Platform`.
4. Node set equals the plan's entity table; node types UPPER_SNAKE_CASE, technology-qualified, no `EXT_`; edge types match declared nodes.
5. Every `referencedFieldName` is a dimension of the metric (or log attribute) its own matcher selects; the cloud/tagging block is exempt.
6. Metric-sourced nodes carry the full block with `primary_tags.` last; no `matchesPhrase` in extraction matchers; no single-quoted DQL strings.
7. Metric keys exist in the plan table and `extension.yaml` (plan table only when there is no `metrics:` block).
8. No `dql.script` reads a `dt.entity.*` field.
9. When a matcher or id component changes to another dimension, search `extension/` (alerts, `alertTemplates`, screens, documents), `docs/` and the plan for the old name before committing, and update every Platform hit. Classic `topology:`, `alerts:` and `func:` metrics keep the classic names.
10. Record the dimension check (the query and the tenant) in the plan; see below.

## Rules

- Never `matchesValue(metric.key, ...)` (or an invented heartbeat) on a log-sourced node.
- Never pad a log-sourced node with the 14 cloud/tagging entries.
- Edge/relationship rows only from the plan, plus the local-deployment HOST edge.

## Metric key spelling in Grail

**Grail does not use the classic `.count` / `.gauge` suffix.** Classic adds it because a classic key carries one payload type; Grail keeps the bare key (Dynatrace docs: *Troubleshooting for Metrics*, "Renaming `count` metrics"; Cisco SD-WAN extension page: `cisco.sdwan.tloc.rx_octets` in Grail, `.count` in classic). A Prometheus counter the classic files select as `istio_requests_total.count` is `istio_requests_total` in every platform query, pipeline matcher, screen and alert template.

- **Platform files:** bare key. **Classic files:** keep the existing `.count` key. Never copy a key between the variants unchanged.
- Verified on data for Istio and the Kubernetes API server: `istio_requests_total`, `pilot_services` and `apiserver_request_total` exist only bare. etcd and kube-state-metrics keys (`etcd_*`, `kube_*`) were not checked on data: apply the same rule and say so.
- The docs describe an automatic classic-to-DQL converter that handles the suffix, so a query it converted is not evidence for the key a `matchesValue(metric.key, ...)` matcher should use.

### Verifying a key on a tenant

```text
metrics | filter matchesValue(metric.key, "<prefix>*") | summarize n=count(), by:{metric.key} | limit 50
```

- Run it with `dtctl --context <name> query "<dql>"` (the context is bound to one tenant; the token needs `storage:metrics:read`).
- Pick a tenant that really scrapes the technology. An empty result means that tenant holds no data for it; it does not show the key is wrong or that the `.count` form is right.
- To compare spellings, run it once with the bare key and once with `.count`; only the one that returns rows is the Grail key.
- Read-only access is enough. Never write to a tenant to test a key.
- If no tenant has data, write "key spelling from documentation, not verified on data" in the plan and the PR description.

## Kubernetes dimensions on scraped series

A metadata extension for a scraped Kubernetes component (etcd, kube-state-metrics, node-exporter, Istio) gets its cluster and node context from the ActiveGate. On a current SaaS tenant the Grail series carry `dt.smartscape.k8s_cluster`, `dt.smartscape.k8s_node` and `k8s.cluster.name`, and do **not** carry `dt.entity.kubernetes_cluster` or `dt.entity.kubernetes_node`. Older tenants still emit the classic dimensions. Never assume which family a tenant has: check it before choosing.

```dql-template
timeseries t=avg(<one metric of the extension>), by:{dt.entity.kubernetes_cluster, dt.smartscape.k8s_cluster, k8s.cluster.name} | limit 3
```

- A null classic dimension in the result means the series do not carry it. A pipeline matcher with `isNotNull(dt.entity.kubernetes_cluster)` then matches nothing and no node forms, with no error.
- Build Platform matchers and `idComponents` from the dimension the series carry. The classic `topology:` block keeps the classic names, because it only runs on tenants that have them.
- A query on the extension's own nodes works after the metric passes the pipeline; the `dt.smartscape.k8s_*` fields above are on the series before it. Say which one a query relies on.
- Write the query, the tenant and the result into the plan (the plan's evidence line). A tenant that holds the extension's series but not the extension still proves the dimensions; it does not prove a node forms.
