# WMI Datasource

WMI datasource syntax: WQL queries against Windows Management Instrumentation, run by OneAgent on the Windows host (local) or from an ActiveGate (remote). The plan's collection location decides which. Requires the plan's datasource type WMI and the flow in [datasource](datasource.md).

Schema: `wmi.schema.json`. Limits: 10 groups, 25 subgroups per group, 100 metrics and 25 dimensions per group/subgroup. Subgroups may nest.

## Structure

`wmi:` is an array of groups; each has a WQL `query`, dimensions and metrics, or `subgroups` for further queries.

```yaml
wmi:
  - group: "Processor"
    interval:
      minutes: 1
    wmiNamespace: "root\\cimv2"          # optional, default root\cimv2
    query: >
      SELECT Name, PercentProcessorTime
      FROM Win32_PerfFormattedData_PerfOS_Processor
      WHERE Name != '_Total'
    dimensions:
      - key: processor_name
        value: "Name"
    metrics:
      - key: my.extension.host.cpu.usage
        value: "PercentProcessorTime"
        type: gauge
```

## Values

Metric and dimension `value` is the WMI property name with no prefix. `const:` and `var:` work for non-WMI values.

## Types

`gauge`, `count` (monotonic, delta computed). `Win32_PerfFormattedData_*` classes already return rates and percentages: use `gauge`. Raw `PerfRawData_*` classes: use `count`. Prefer formatted classes.

## Namespace

`wmiNamespace` selects a non-default namespace; backslashes must be escaped in YAML strings (`"root\\cimv2"`).

| Namespace | Contents |
|---|---|
| `root\cimv2` | Standard Windows classes (default) |
| `root\MSCluster` | Failover Clustering |
| `root\MicrosoftSqlServer` | SQL Server (older) |
| `root\Microsoft\SqlServer\ComputerManagement15` | SQL Server 2019 |

Common classes: `Win32_PerfFormattedData_PerfOS_Processor`, `Win32_PerfFormattedData_PerfOS_Memory`, `Win32_PerfFormattedData_PerfDisk_LogicalDisk`, `Win32_PerfFormattedData_Tcpip_NetworkInterface`, `Win32_Service`. Test queries in `wbemtest.exe` or `Get-WmiObject` before adding them.

## Events and logs

A subgroup's `type` is `metric` (default), `notificationEvent` or `logfileEvent`. A non-metric subgroup must not have `metrics`.

```yaml
- group: "System Events"
  subgroups:
    - subgroup: "Application Log"
      type: logfileEvent
      query: >
        SELECT TimeGenerated, SourceName, Message, EventCode
        FROM Win32_NTLogEvent WHERE Logfile = 'Application' AND EventType = 1
      dimensions:
        - key: event_source
          value: "SourceName"
```

## Feature sets

`featureSet` on group or subgroup; see [datasource](datasource.md), Feature sets. Never `featureSet: default`.
