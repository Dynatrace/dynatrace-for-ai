# Crossing Layers

Smartscape is the source of truth for relationships between entities: query it rather than
assuming an edge. This reference holds only what Smartscape cannot tell you: which layer pairs
are worth crossing, for which symptoms, and the join keys for links Smartscape does not model.
Load dt-dql-essentials for the `traverse`, `smartscapeEdges` and `references[...]` syntax before
a traversal; without it, use the join keys below and say that the traversal was degraded.

## Resolution Order

1. Query Smartscape for an edge between the two entities.
2. No edge found, or the pair is listed under Join Keys Smartscape Does Not Model: use the join key.
3. Neither resolves: report the lower layer as **unexamined**, never as ruled out. A layer you
   could not query, reported as eliminated, is how an analysis reaches a confident wrong answer.

## Layer Pairs Worth Crossing

`A -> B` reads: symptoms in A can be caused by problems in B. Traverse forward to move toward a
cause; backward traversal gives the blast radius, not the mechanism. The table says whether a
crossing is worth it and for which symptoms, never the edge type: edges vary by environment, so
discover the actual edge with `smartscapeEdges` at traversal time.

| Pair | Symptoms that justify the crossing |
|---|---|
| process -> host | Resource saturation, GC stalls, I/O wait |
| container -> Kubernetes | Restarts, evictions, scheduling failures |
| Kubernetes -> host | Restarts concentrated on one node, node pressure |
| Kubernetes -> cloud | Volume binding failure against a cloud-provisioned storage class |
| host -> cloud | Instance stalls, volume or disk errors, capacity changes |

**Lower-layer IDs already in scope.** When the problem record or earlier results already carry
entity IDs for a pair's lower layer (for example host IDs in `smartscape.affected_entities`),
run that layer's cheap checks whatever the symptom, as one aggregated query across the IDs: the
data costs nothing extra. Use the Smartscape ID fields (`dt.smartscape.*`, `smartscape.*`).

**Steal time splits host -> cloud in two.** On a cloud instance the cause is the provider's host:
use the host -> cloud pair. On an on-premises virtual machine the cause is the hypervisor, which
has no entity to traverse to: report the hypervisor layer as unexamined.

A symptom confined to one entity, whose expert skill describes a failure mode that starts in
that layer, needs no crossing. A condition that is only this layer's view of a lower layer
(a node's `DiskPressure`, `MemoryPressure` or `PIDPressure`, a pod evicted for a node resource)
is the signal to cross: the cause sits below.

## Join Keys Smartscape Does Not Model

Use only when no Smartscape edge connects the two entities.

| Link | Join on |
|---|---|
| Cloud entity -> cloud account | Account ID and region |

## Scope

A crossing narrows, never widens. When a traversal or join resolves to more than a handful of
entities, the key is too coarse: say so and start from a narrower entity rather than
investigating the whole layer.
