# Python Datasource

Python datasource: custom collection code in the `dynatrace_extension` SDK, run by the EEC on OneAgent (local) or ActiveGate (remote). Use only when the plan says Python (no JMX/SQL/SNMP/WMI/Prometheus fit, or custom processing is needed). Requires the plan and the flow in [datasource](datasource.md).

Schema: `python.schema.json`. SDK docs: the `dynatrace-extensions/dt-extensions-python-sdk` GitHub repository, `docs/`.

## extension.yaml `python:` block

```yaml
python:
  runtime:
    module: my_module            # module directory name; needed whenever code ships
    version:
      min: "3.14"                # omit max: an upper bound blocks the next EEC runtime
  activation:                    # at least one of local / remote
    local:
      path: activationSchema.json
    remote:
      path: activationSchema.json
      split:                     # optional: partition an endpoint list across tasks
        propertyPath: /pythonRemote/endpoints
        bucketSizePath: /pythonRemote/bucketSize
  featureSets:
    - featureSet: default
      metrics:
        - key: my.extension.metric.one
    - featureSet: advanced
      metrics:
        - key: my.extension.metric.advanced
```

- The scaffold already wrote this block, with `runtime.module`, `version.min` and a `remote` activation pointing at a remote-only `activationSchema.json`. Edit it in place; never append a second `python:` key (duplicate key). For a LOCAL plan, rename `activation.remote` to `activation.local` and the schema's `pythonRemote` type and binding to `pythonLocal`. For BOTH, split the schema into the two files described under activationSchema.json. Then add `featureSets`.
- `runtime.version.min` enum is exactly `"3.9"`, `"3.10"`, `"3.14"`; use `"3.14"`.
- `featureSets:` is a property of `python:`, never a root key. Here `default` is named explicitly and required with at least one metric (the opposite of declarative datasources). Each key listed also needs a `metrics:` metadata entry and a `report_metric` call. Histogram derived keys are not listed; non-default sets still need `featureSetsMetadata`.
- `split` paths are JSON pointers into the wrapped activation document and start `/pythonRemote/`.

## Module

```python
# {module}/__main__.py
from dynatrace_extension import Extension, Status, StatusValue

class MyExtension(Extension):
    def initialize(self):                     # once at startup
        config = self.activation_config
        self.host = config.get("host", "localhost")

    def query(self):                          # every collection interval; keep non-blocking
        try:
            self.report_metric("my.extension.metric.one", self._fetch(), dimensions={"instance": self.host})
            return Status(StatusValue.OK)
        except Exception as e:
            return Status(StatusValue.GENERIC_ERROR, str(e))

def main():
    MyExtension.run()

if __name__ == "__main__":
    main()
```

- `self.activation_config` is the bound object unwrapped: a field at `#/types/pythonRemote/properties/host` is `self.activation_config.get("host")`, not `["pythonRemote"]["host"]`. Use it for all connection parameters; never hardcode.
- Write real fetch logic for the protocol implied by the plan's `Source`. Call `report_metric` for every metric key in the plan.
- Non-stdlib dependencies go in `setup.py` `install_requires` and `requirements.txt`; bundle with `dt-sdk wheel` before packaging (`dt-sdk build` runs it for you).

## Reporting metrics

`report_metric` reports a gauge unless told otherwise. A `count` row without `metric_type=` ships as a gauge and nothing fails; every `sum()`, rate and alert built on it is silently wrong. `from dynatrace_extension import MetricType, SummaryStat`.

| Plan `Type` | Call |
|---|---|
| `gauge` | `self.report_metric(key, value, dimensions={...})` |
| `count`, per-interval source | add `metric_type=MetricType.COUNT` |
| `count`, cumulative source | `metric_type=MetricType.DELTA` (sends a `count,delta=` line; keep the previous value in the extension) |
| `histogram` | pass `SummaryStat(value_min, value_max, value_sum, value_count)` as the value |

For a monotonic total that resets on restart (Prometheus `_total`, SNMP Counter32), a negative difference is a restart: skip that interval rather than reporting it. Comment which of COUNT/DELTA was chosen and why.

```python
delta = stats.total_checkouts - self._previous_checkouts
self._previous_checkouts = stats.total_checkouts
self.report_metric("my.extension.checkouts", delta, dimensions={"instance": self.host}, metric_type=MetricType.DELTA)
self.report_mint_lines(["my.metric 1 {'dimension':'value'}"])   # pre-formatted MINT lines
```

## Reporting events and logs

| Method | Purpose |
|---|---|
| `self.report_event(title, description, properties={}, severity=Severity.INFO, send_immediately=False)` | Log event; batched unless `send_immediately=True` |
| `self.report_dt_event(event_type=DtEventType.X, title, entity_selector, properties={})` | Davis event |
| `self.get_fields_dimensions(endpoint)`, `self.get_tags_dimensions(endpoint)` | Endpoint primary fields / tags (drop empty values: `{k: v for k, v in d.items() if v != ""}`) |

`Severity`: `EMERGENCY`, `ERROR`, `ALERT`, `CRITICAL`, `SEVERE`, `WARN`, `NOTICE`, `INFO`, `DEBUG`.
`DtEventType`: `AVAILABILITY_EVENT`, `CUSTOM_INFO`, `CUSTOM_ALERT`, `CUSTOM_ANNOTATION`, `CUSTOM_CONFIGURATION`, `CUSTOM_DEPLOYMENT`, `ERROR_EVENT`, `MARKED_FOR_TERMINATION`, `PERFORMANCE_EVENT`, `RESOURCE_CONTENTION_EVENT`.

Events that must attach to an entity carry these properties:

| Property | Value |
|---|---|
| `dt.event.allow_entity_remapping` | `"true"` / `"false"`: map to an entity without explicit properties |
| `dt.event.preferred_entity_type` | Classic entity type to remap to, e.g. `"controlm:job"` |
| `dt.smartscape_source.type` / `dt.smartscape_source.id` | Smartscape node type string and node id |
| `dt.smartscape.{node_type}` | Same id; `{node_type}` is the lowercase source type |

Node id: `from dt_ppx_utils import smartscape_id`; `smartscape_id("TYPE", {"component_1": v1, "component_2": v2})`. Component order must match the order in the OpenPipeline configuration or a different id results.

## Status

Every `query()` must end by returning a status (the SDK also accepts `self.report_status(...)`); a missing one shows the extension healthy despite errors. `from dynatrace_extension import Status, StatusValue, EndpointStatuses, EndpointStatus`.

`StatusValue`: `OK`, `GENERIC_ERROR`, `INVALID_CONFIG_ERROR`, `AUTHENTICATION_ERROR`, `DEVICE_CONNECTION_ERROR`, `WARNING` (non-breaking).

- No endpoints: return a single `Status(StatusValue.OK, "")`.
- Multiple targets: create `EndpointStatuses()` at the start of every `query()` (so old values do not persist), `add_endpoint_status(EndpointStatus(endpoint_id, StatusValue.OK, ""))` per endpoint (id = URL or hostname), and return it.
- Endpoint list in `query()` suits few, homogeneous endpoints queried sequentially; `split` suits large counts to parallelise across tasks. They combine: `split` partitions, each task reports `EndpointStatuses` for its slice.

## activationSchema.json

This is a Dynatrace settings schema, not JSON Schema; a plain JSON Schema file will not load. Differences: field types are widget names (`text`, `secret`, `integer`, `boolean`, `list`, `enum`); mandatory means `"nullable": false` (no `required` array); length/range go in a `constraints` array; a type reference is `{"type": {"$ref": "#/types/..."}}`.

- A `"nullable": true` property must not have a `default`; the tenant rejects it on validate. Give `default` only to `"nullable": false` properties.
- Local (OneAgent) and remote (ActiveGate) need separate schema files: `python.activation.local.path` binds `pythonLocal` in one, `python.activation.remote.path` binds `pythonRemote` in the other (own `schemaId`, e.g. `<name>.remote_activation`). One file cannot serve both. Declare only the targets the plan's Datasource section names.

The top-level `properties` binding is load-bearing: a `types` entry nothing binds renders an empty form. Bind `pythonRemote` for remote (the `split` paths rely on that name) and `pythonLocal` for local. An extension that supports both contexts is uncommon: give each context its own schema file with its own binding (`local_activationSchema.json` binds only `pythonLocal`, `remote_activationSchema.json` only `pythonRemote`) and point `activation.local` and `activation.remote` at them, as the IBM MQ extension does.

```json
{
  "dynatrace": "1",
  "schemaId": "my_extension.activation",
  "displayName": "My extension configuration",
  "ownerDevelopment": "dynatrace",
  "ownerProductManagement": "dynatrace",
  "maturity": "GENERAL_AVAILABILITY",
  "allowedScopes": ["tenant"],
  "multiObject": false,
  "types": {
    "endpoint": {
      "type": "object",
      "displayName": "Endpoint",
      "summaryPattern": "Endpoint {url}",
      "properties": {
        "url": {
          "type": "text", "displayName": "URL", "nullable": false, "default": "",
          "constraints": [{"type": "LENGTH", "minLength": 1, "maxLength": 500}]
        },
        "password": {"type": "secret", "displayName": "Password", "nullable": true}
      }
    },
    "pythonRemote": {
      "type": "object",
      "displayName": "My extension",
      "properties": {
        "endpoints": {
          "type": "list", "displayName": "Endpoints", "nullable": false, "minItems": 1, "maxItems": 100,
          "items": {"type": {"$ref": "#/types/endpoint"}},
          "metaData": {"addItemButton": "Add endpoint"}
        },
        "log_level": {"type": {"$ref": "#/enums/log_level"}, "displayName": "Log level", "nullable": true}
      }
    }
  },
  "properties": {
    "pythonRemote": {"displayName": "My extension", "type": {"$ref": "#/types/pythonRemote"}}
  },
  "enums": {
    "log_level": {
      "type": "enum", "displayName": "Log level",
      "items": [{"value": "INFO", "displayName": "INFO"}, {"value": "DEBUG", "displayName": "DEBUG"}]
    }
  }
}
```

Other widgets seen in shipped schemas: `"subType": "credential"` with `"referencedType": "USERNAME_PASSWORD"` on a `text` field (credential vault picker), and `"precondition": {"property": "x", "type": "EQUALS", "expectedValue": true}` (also `"type": "OR"` with a `preconditions` list) to show a field conditionally.

## Verify (Python)

```bash
uv run <skill-dir>/scripts/check.py python-module extension {module}   # compiles __main__.py, parses activationSchema.json, lists report_metric calls
```

- Fields declared in the activation schema match the keys read from `self.activation_config`.
- Every `count` or `histogram` plan row has `metric_type=` or `SummaryStat` at its call site.
- `query()` returns a status on every path; every non-default feature set has `featureSetsMetadata`.
