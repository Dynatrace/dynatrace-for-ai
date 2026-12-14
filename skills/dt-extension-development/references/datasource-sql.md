# SQL and JDBC Datasource

SQL datasource syntax: query groups against a relational database. Requires the plan's datasource type (SQL/JDBC) and the flow in [datasource](datasource.md).

Schema: `sql.schema.json` covers all seven `sql{Engine}:` keys; `jdbc:` has its own `jdbc.schema.json`.

## Keys

One datasource key per extension:

| Key | Database |
|---|---|
| `sqlOracle` | Oracle |
| `sqlServer` | Microsoft SQL Server |
| `sqlPostgres` | PostgreSQL |
| `sqlMySql` | MySQL / MariaDB |
| `sqlSnowflake` | Snowflake |
| `sqlHana` | SAP HANA |
| `sqlDb2` | IBM Db2 |
| `jdbc` | any database with a JDBC driver |

Each key holds an array of groups (max 20). A group has an inline `query` or `subgroups` (max 20), each with its own query. Limits: 100 metrics and 25 dimensions per group/subgroup.

## Values

- Metric, dimension and attribute values use `col:{column}`. Without the prefix the value is a literal string.
- `const:` and `var:{var-id}` are for values not obtainable from the result set. Prefer SELECTing everything as columns; alias them (`count(*) AS connections`).
- Group-level dimensions cascade to all subgroups; declare shared context (database name, instance) once on the group. Subgroups may add their own.
- Row-per-series comes from the query returning multiple rows plus `col:` dimensions. There is no `table:` flag (SNMP only); `additionalProperties: false` rejects it.
- Use `count` for monotonically increasing counters.
- Do not write existence-check queries (`SELECT 1`, `COUNT(*) > 0`, boolean flags): they bill for no operational value.

## Scheduling and timeout

Either `interval` (`minutes: 5`) or `schedule` (Unix cron, `minute hour day month weekday`, with `?` required in the day-of-month or day-of-week field, e.g. `"0 * ? * 5"`), not both. `timeout: "30s"` limits a single query.

```yaml
sqlPostgres:
  - group: "Connection Stats"
    interval:
      minutes: 1
    query: >
      SELECT datname, numbackends, xact_commit
      FROM pg_stat_database WHERE datname NOT IN ('template0', 'template1')
    dimensions:
      - key: database_name
        value: "col:datname"
    metrics:
      - key: my.extension.pg.connections.active
        value: "col:numbackends"
        type: gauge
      - key: my.extension.pg.transactions.committed
        value: "col:xact_commit"
        type: count
```

Subgroups: replace the group's `query`/`metrics` with `subgroups: [{subgroup: "...", query: "...", metrics: [...]}]`.

## Log ingest

`ingest: log` on a group or subgroup (default `metrics`). Requires an `attributes` array containing a `content` attribute; `dimensions` and `metrics` are not allowed.

```yaml
- group: "Slow Query Log"
  ingest: log
  query: "SELECT query, duration FROM pg_stat_activity WHERE state = 'active'"
  attributes:
    - key: content
      value: "col:query"
    - key: duration
      value: "col:duration"
```

## JDBC

The `jdbc:` block carries top-level fields beside `groups`. Write all seven: the schema requires four, but without the rest an operator gets no message when a connection fails.

| Field | Required | Purpose |
|---|---|---|
| `driverClassName` | yes | Fully qualified driver class, e.g. `com.informix.jdbc.IfxDriver` |
| `validationQuery` | yes | Query verifying the connection is live |
| `versionQuery` | yes | Query returning the database version string |
| `groups` | yes | Same shape as other engines |
| `connectionStringPattern` | no | Regex for valid connection strings |
| `errorMessage` | no | Shown when connecting fails |
| `connectionStringPatternErrorMessage` | no | Shown when the pattern does not match |

```yaml
jdbc:
  driverClassName: "com.informix.jdbc.IfxDriver"
  connectionStringPattern: "^jdbc:informix-sqli://.*$"
  errorMessage: "Cannot connect to Informix. Check host, port, and credentials."
  connectionStringPatternErrorMessage: "Invalid connection string. Expected host:port/database:INFORMIXSERVER=server"
  validationQuery: "SELECT 1 FROM SYSTABLES WHERE TABID = 1"
  versionQuery: "SELECT DBINFO('version','full') FROM SYSTABLES WHERE TABID = 1"
  groups:
    - group: "Session Stats"
      query: "SELECT sid, username, status FROM SYSSESSIONS"
      dimensions:
        - key: session_id
          value: "col:sid"
      metrics:
        - key: my.extension.informix.sessions.active
          value: "col:status"
          type: gauge
```

The driver `.jar` is never packaged in the extension. The user obtains it from the vendor and deploys it to every ActiveGate running the extension: Linux `/var/lib/dynatrace/remotepluginmodule/agent/conf/userdata/libs/` (the `dtuserag` user needs read access, e.g. chmod 775), Windows `C:\ProgramData\dynatrace\remotepluginmodule\agent\conf\userdata\libs\`.

## Feature sets

`featureSet` on group or subgroup; see [datasource](datasource.md), Feature sets. Never `featureSet: default`.
