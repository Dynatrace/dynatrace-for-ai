# Plan: entity model

Defines the `### Entity Model` section of the plan ([plan](plan.md)): logical entities and relationships, independent of deployment target and extension kind. The topology step renders them as classic `technology:entity_type` types and/or UPPER_SNAKE_CASE OpenPipeline Smartscape nodes; screens bind to them. A plan without the section stops the topology step.

## Entities

| Column | Meaning |
|---|---|
| Entity | Logical name ("Redis instance"); slug = lowercased, hyphenated |
| Id dimensions | Dimension(s) uniquely identifying an instance: classic `idPattern` `{dimension}` / OpenPipeline `idComponents` |
| Instance name | Display-name pattern, e.g. `{instance_name}` |
| Attributes | Dimensions surfaced as entity attributes. List an id dimension here only if independently useful to display |
| Identifying metric | One metric key appearing exactly once per instance: OpenPipeline node/edge `matchesValue` and classic source `condition` |

## Relationships

Columns `From | To | Type`. `To` may be another entity in the table or a built-in (`HOST`, `PROCESS_GROUP_INSTANCE`, ...). Type is one of `INSTANCE_OF`, `RUNS_ON`, `CHILD_OF`, `CALLS`, `PART_OF`, `SAME_AS` (rendered lowercased as OpenPipeline `edgeType`).

| Type | Use when |
|---|---|
| `RUNS_ON` | Entity executes on infrastructure, almost always the edge to `HOST` or `PROCESS_GROUP_INSTANCE`; the most common edge |
| `PART_OF` | Member of a larger grouping of a different type (node of a cluster, database of a server) |
| `CHILD_OF` | Strict containment, usually same technology (partition of a topic) |
| `INSTANCE_OF` | Running instance of a definition/template |
| `CALLS` | Invokes another entity over the network |
| `SAME_AS` | The same real thing Dynatrace already models: merges identities, not a hierarchy |

Connect every entity to the infrastructure it runs on where knowable; without `RUNS_ON` to a host the entity floats unattached in Smartscape. A plan with no buildable relationships is normal (appliances without OneAgent, exporters with no host identifier): keep the table and header, leave the body empty, explain in Notes. Never delete the table or invent an edge to fill it.

## Notes

Prose under the tables for what columns cannot express; **an omitted relationship with no note is indistinguishable from an oversight**:

- A relationship that should exist but cannot be built because no dimension identifies the target. Example: `**Notes:** no RUNS_ON edge to HOST — the exporter exposes no host or pod identifier in any series; requires a relabel rule adding one, or accepting unattached entities.`
- An id dimension missing from some series (test data confirms whether a candidate id appears on **every** series, which topology needs).
- A dimension whose cardinality needs watching.
- Host identifiers that do not mean what they appear to: a `k8s.pod.name` attached by a collector's `hostmetrics` receiver identifies the collector's pod, not the monitored technology's. Do not build the edge on it. Verify against the tenant that an ingested host identifier actually resolves to a `HOST` entity.

For a metadata extension every Notes entry becomes a prerequisite with a named owner (no lever exists except the ingest configuration): see [plan-metadata](plan-metadata.md).
