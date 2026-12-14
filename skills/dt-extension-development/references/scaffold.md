# Scaffold


Creates the project directory from the plan: the `extension.yaml` header, the directory tree and build files. Requires a plan with `### Extension Kind`, `### Technology` and `### Datasource`; no project files may exist yet.

The scaffold writes the header only. No datasource block, `metrics:`, `topology:`, `screens:`, `dashboards:`, `alerts:` or artifact JSON: later steps own those. `scripts/scaffold.py` is authoritative; do not hand-write the tree or post-edit rendered files (fix the template and re-render instead).

## Inputs

From the plan (state each value in the pre-run ask, before the script runs):

| Value | Flag | Derivation |
|---|---|---|
| Extension id | `--extension_id` | `custom:{technology}`, see name rule (`com.dynatrace.extension.{technology}` is also accepted) |
| Type | `--extension_type` | Datasource = Python: `python`. Extension Kind = Metadata: `metadata`. Any other datasource: `declarative` |
| Title | `--title` | display name from `### Technology` |
| Tech | `--tech` | technology name |
| Datasource | `--datasource` | `jdbc`, `jmx`, `pmi`, `prometheus`, `snmp`, `sql`, `wmi`; declarative only. SNMP traps use `snmp`. Omit for `python` and `metadata` (they are types, not datasources) |
| Module name | `--module_name` | python only: technology with underscores (`ibm-mq-appliance` -> `ibm_mq_appliance`) |


Not in the plan, ask the user (or state the assumption when no questions are possible): `--extension_description` (one line), `--category`, `--vendor`.

**Name rule.** Always `custom:` followed by the technology: a tenant accepts a locally signed extension only under that prefix. Technology only, hyphenated, no datasource prefix, no `-extension` suffix, no dots inside the segment. Drop the vendor when the remainder still names what is monitored (`custom:vinyl-cache`, `custom:proxmox`); keep it when not (`ibm-mq`, `arista-eos`). Never strip below the technology (`mq`, `eos`). Metric key prefixes do not name the extension. The vendor goes in the `vendor:` keyword. The id need not match the directory name. The script accepts any id made of lowercase letters, digits, hyphens, periods, colons and underscores (the characters a Dynatrace metric-ingestion dimension key allows; uppercase and spaces are rejected, nothing is lowercased for you), for example `com.dynatrace.extension.<technology>` for Dynatrace-owned projects, and prints a note for any id that does not start with `custom:`: a tenant accepts a locally built extension only under `custom:`, so the build phase stages it under that name and verification reports any other name.

**Keywords** are lowercased by the script. `keywords` is a defined root property of the extension schema (max 10 strings); `category` and `vendor` are entries inside it, not root keys. The root has `additionalProperties: false`, so a root-level `category:` or `vendor:` fails validation, and a YAML comment has no effect.

## Schema version

Omit `--schema_version` by default: the script pins the latest release of the schema repository into `minDynatraceVersion` and `minEECVersion`. Pass it only when the user names one. For a metadata extension, delete the `minEECVersion` line the script writes (see the upgrade section for why). The format is `1.NNN.0`, and a version above the latest release is rejected. Releases skip numbers, so a well-formed version may not exist (`1.336.0`); the download in the verification step is what proves it. Do not recall versions from memory or docs examples.

## Command

```bash
uv run <skill-dir>/scripts/scaffold.py PROJECT_DIR \
  --extension_id custom:TECH \
  --extension_description "One-line description" \
  --extension_type declarative \
  --title "title" --category "category" --tech "tech" --vendor "vendor" \
  --datasource jmx \
  [--schema_version 1.NNN.0] [--module_name module_name] [--overwrite]
```

Needs Python 3.10+ and network access (GitHub releases API; honours `GITHUB_TOKEN`). The script finds its templates relative to itself, so it runs from any working directory. `PROJECT_DIR` is the absolute path of the cloned repository the project is created in, never a path inside this skill.

## What it creates


The tree is fixed per extension type. It has no deployment-target variants: `### Deployment Target` and `### Artifact Checklist` are not inputs. Do not create `dashboards/`, `alerts/`, `screens/`, `documents/` or `openpipeline/` here; later steps create their own directories, and their presence is read as the chosen variant.

| Path | Declarative / metadata | Python |
|---|---|---|
| `extension/extension.yaml` (header; python adds the `python:` block) | yes | yes |
| `extension/activationSchema.json` (activation UI schema) | | yes |
| `{module_name}/__init__.py`, `__main__.py` (extension source) | | yes |
| `activation.json` (local test activation), `setup.py` | | yes |
| `.gitignore`, `README.md` (with generated project tree) | yes | yes |

The descriptor lives at `extension/extension.yaml` for every type:

```yaml
name: custom:TECH
version: 0.0.1
minDynatraceVersion: 1.NNN.0
minEECVersion: 1.NNN.0
author:
  name: Dynatrace

keywords:
  - title:...
  - category:...
  - tech:...
  - vendor:...
  - icon:None
  - entity:None
```

`version: 0.0.1` is the start value of a new scaffold (do not hand-edit); an upgraded extension has already shipped and keeps its own version plus the upgrade's bump. `icon:None` and `entity:None` are literals: the entity keyword is set once topology defines the entity types, the icon when the extension's listing is created. Keep them.

## Existing directory

- The target directory is created if missing; it may be an existing repository clone.
- The script checks every destination first; if any file exists it writes nothing and lists the collisions. `--overwrite` replaces them.
- Before using `--overwrite` or re-running, inspect the tree. If it holds anything owned by a later step (`metrics:`, a populated `activationSchema.json`, `topology:`, `screens:`, dashboards, alerts), stop and show the user; do not overwrite, move or delete it, even if committed (a commit makes it recoverable, not disposable). A descriptor pinning a different `minDynatraceVersion` than requested is a question for the user, not a reason to regenerate.
- A descriptor that is complete but missing sibling files: report which files are missing and let the user decide; do not re-run over the rest.


## `minDynatraceVersion` for an upgrade

Pinning the latest release (the new-extension default) raises the floor and locks out every tenant below it. Instead:

1. List the descriptor features the upgrade uses (`documents` screens and dashboards, `alertTemplates`, `openpipeline`, `topology` types).
2. Fetch the schemas for the **lowest** candidate release (`--schema_version`) and validate the finished descriptor and every document against it; move up one release at a time until all validates. That release is the proposed floor. The schema is the evidence, not documentation prose: one run found the docs placing `documents.screens` and `openpipeline` at 1.330.0 while the 1.330.0 to 1.340.0 schemas reject `documents.screens`, which first validates at 1.341.0. If one property sets the floor (for example `dt.smartscape_source.id` in an alert `eventTemplate`, first valid at 1.345.0), name it so the user can drop it.
3. Tell the user the floor, the value it replaces, and that a schema pass proves the *schema* accepts the file, not that a tenant of that release renders it. Never go below the old value or above the latest release.

Set `minEECVersion` to the same value only for an extension that runs on an Extension Execution Controller (a datasource extension). A metadata extension runs nothing on an EEC: leave `minEECVersion` out and say so.


## Errors

| Message | Fix |
|---|---|
| `--datasource is required for declarative` / `must be omitted for ...` | pass the plan's datasource; omit for `python` and `metadata` |
| `--module_name is required for python` / `must be a lowercase python identifier` | underscores, not hyphens |
| `schema version must look like 1.345.0` / `cannot be higher than the latest release` | fix the format, use the version named in the message, or omit the flag |
| `refusing to overwrite existing files` | see Existing directory |
| `could not reach the schema release API` | retry, or pass a known `--schema_version` and set `GITHUB_TOKEN` if rate-limited |
| `invalid choice` for `--datasource` | choices are `jdbc jmx pmi prometheus snmp sql wmi` |

## Verify


1. Parse the descriptor and assert, rather than eyeball: `name` equals the id; `author` is a mapping with `name: Dynatrace`; `version` is `0.0.1` (an upgraded extension carries its own version instead); `minDynatraceVersion` equals the pinned version and so does `minEECVersion`, except on a metadata extension, where `minEECVersion` is absent; `keywords` has exactly six entries (`title`, `category`, `tech`, `vendor`, `icon:None`, `entity:None`); no duplicate or non-schema root keys.

   ```bash
   uv run <skill-dir>/scripts/check.py parse PROJECT_DIR/extension/extension.yaml
   ```

   Then read the file and assert each value listed above.
2. No unsubstituted tokens (`safe_substitute` never fails, so a run can succeed half-rendered). Expect `no unrendered tokens`; `$ref` in `activationSchema.json` is JSON Schema, not a token.

   ```bash
   uv run <skill-dir>/scripts/check.py tokens PROJECT_DIR
   ```
3. Python only: `extension/extension.yaml` has one `python:` block with `runtime.module` equal to the module name and `runtime.version.min` the quoted string `"3.14"`; `setup.py` names the module. `uv run <skill-dir>/scripts/check.py python-block PROJECT_DIR/extension/extension.yaml MODULE` checks all three (a plain parse hides a duplicate key).
4. Compare `find PROJECT_DIR -not -path '*/.git/*' | sort` with the table above; no extra directories.
5. Fetch the schema bundle for the pinned version once, so every later step finds it (see SKILL.md, Schemas):

   ```bash
   uv run <skill-dir>/scripts/schema.py --version 1.NNN.0 && uv run <skill-dir>/scripts/schema.py --check --version 1.NNN.0
   ```

   The second command works offline and prints the schema directory, a temp directory keyed by version. It succeeds only when the bundle is complete (`extension.schema.json`, the metric, alert, OpenPipeline and four screen schemas), so no manual check of the files is needed; an interrupted download leaves nothing behind. `--check` requires `--version`. Report the path. Do not copy schemas into the project.

## Rules

- Scaffold only from a plan; never into a tree that already holds later-step content. A populated existing project is never scaffolded over.
- The id is the technology; a new scaffold's version stays `0.0.1` (an upgraded extension keeps its prior version plus the bump: `0.0.1` there is a downgrade); keywords are exactly six entries.
- Report ready only when every check passes and the schema directory path is known.
- After this step: datasource extensions continue with the datasource step; metadata extensions continue with the datasource step only for the `metrics:` block (skipped when the metadata already exists), then topology.
