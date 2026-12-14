# SNMP Datasource


SNMP datasource syntax: OID polling (`snmp:`) and trap reception (`snmptraps:`). Requires the plan's datasource type SNMP and the flow in [datasource](datasource.md).

Schemas: `snmp.schema.json`, `snmptraps.schema.json`. One of each key per extension; both may coexist.

## Polling structure

Limits: 10 groups, 10 subgroups per group, 100 metrics and 25 dimensions per group/subgroup.

```yaml
snmp:
  - group: "System"
    interval:
      minutes: 1
    dimensions:
      - key: sys_name
        value: "oid:1.3.6.1.2.1.1.5.0"          # sysName
    metrics:
      - key: my.extension.device.uptime
        value: "oid:1.3.6.1.2.1.1.3.0"          # sysUpTime
        type: gauge
    subgroups:
      - subgroup: "Interface Table"
        table: true                              # one series per table row
        dimensions:
          - key: if_index
            value: "oid:1.3.6.1.2.1.2.2.1.1"
          - key: if_name
            value: "oid:1.3.6.1.2.1.31.1.1.1.1"
        metrics:
          - key: my.extension.network.interface.traffic.in
            value: "oid:1.3.6.1.2.1.2.2.1.10"   # ifInOctets; octets is the unit, keep it out of the key
            type: count
```

- Group dimensions apply to every metric in the group and its subgroups (here `sys_name` is on each interface row). Declare a dimension on a subgroup only when specific to it. This makes device-level and per-interface entities relatable.
- `table: true` (subgroup only) walks the table OID, one series per row, the row index appended to the OIDs automatically. Required for any table-column OID; without it only the scalar is read.

## Dimension value prefixes

| Prefix | Source |
|---|---|
| `oid:{OID}` | Value of the OID |
| `const:{text}` | Constant |
| `var:{var-id}` | Extension variable from the activation config |
| `this:{property}` | Property of the monitored device, e.g. `this:device.address` |

With `const:`, `var:` or `this:`, the `filter` field is not allowed on that dimension.

## Metric types

| Type | Use |
|---|---|
| `gauge` | Point-in-time value |
| `count` | Monotonic counter; Dynatrace computes the delta. Use for Counter32/Counter64 (interface octets, packets) |

## Traps

```yaml
snmptraps:
  - group: "Trap Events"
    dimensions:
      - key: trap_oid
        value: "oid:1.3.6.1.6.3.1.1.4.1.0"      # snmpTrapOID
      - key: agent_address
        value: "const:unknown"
    metrics:
      - key: my.extension.device.traps          # plural noun, not a `.count` suffix
        value: "const:1"
        type: count
```

Trap groups support `dimensions` and `metrics` only: no `subgroups`, no `table`. Max 5 dimensions per group. Because there are no subgroups, a trap feature set is all-or-nothing per group.

## Feature sets

`featureSet` on `snmp` groups and subgroups and on `snmptraps` groups; see [datasource](datasource.md), Feature sets. Never `featureSet: default`.

Prefer standard MIB OIDs, with the MIB name in a comment.
