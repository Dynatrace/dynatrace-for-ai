# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml"]
# ///
"""Offline consistency checks for an extension project (no network, no tenant).

Usage:
    uv run <skill-dir>/scripts/check.py <check> [args]

Checks:
    parse GLOB...                  every matched .json / .yaml / .yml file parses
    root-keys EXT SCHEMAS          extension.yaml root keys are allowed by extension.schema.json
    units EXT SCHEMAS              every metrics[].metadata.unit is in the Unit enum
    feature-sets EXT               no `default` named; featureSet ids and featureSetsMetadata match
    scope EXT                      the datasource step wrote no out-of-scope block or artifact file
    tokens PROJECT                 no unrendered ${...} or <%=...%> token is left in the project
    python-block EXT MODULE        exactly one `python:` block with the module and a string version
    python-module EXT_DIR MODULE   __main__.py compiles, activationSchema.json parses, report_metric calls
    dashboard-nodes EXT_DIR        smartscape node types declared by pipelines vs referenced by dashboards

EXT is extension/extension.yaml, SCHEMAS the schema bundle directory printed by schema.py.
Globs are expanded here, so quote them and they work in any shell.
Exit code: 0 clean, 1 a check reported a problem, 2 usage or load error.
"""
import glob
import json
import py_compile
import re
import sys
from pathlib import Path

import yaml

# Blocks and directories the datasource step must leave alone.
OUT_OF_SCOPE_BLOCKS = ("topology", "screens", "dashboards", "documents", "alerts", "alertTemplates")
DATASOURCE_STEP_FILES = {".gitkeep", "extension.yaml", "activationSchema.json"}
TOKEN_PATTERNS = {"${": re.compile(r"\$\{"), "<%=": re.compile(r"<%=")}
TOKEN_SUFFIXES = {".yaml", ".yml", ".json", ".md", ".py"}


def load_yaml(path):
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def usage_error(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def check_parse(patterns):
    """Parse every file matched by the globs; JSON by extension, otherwise YAML."""
    failures = 0
    matched = 0
    for pattern in patterns:
        for name in sorted(glob.glob(pattern, recursive=True)):
            matched += 1
            try:
                (load_json if name.endswith(".json") else load_yaml)(name)
            except Exception as error:  # parse errors differ per library
                print(f"INVALID: {name}: {error}")
                failures += 1
    if matched == 0:
        print("NO FILES MATCHED: " + " ".join(patterns))
        return 1
    print("all parse" if failures == 0 else f"{failures} file(s) failed")
    return 1 if failures else 0


def check_root_keys(ext, schemas):
    document = load_yaml(ext)
    allowed = load_json(Path(schemas) / "extension.schema.json")["properties"].keys()
    rejected = [key for key in document if key not in allowed]
    print("root keys OK" if not rejected else "REJECTED ROOT KEYS: " + ", ".join(rejected))
    return 1 if rejected else 0


def check_units(ext, schemas):
    document = load_yaml(ext)
    schema = load_json(Path(schemas) / "metric.metadata.schema.json")
    allowed = set(schema["definitions"]["enums"]["Unit"]["enum"])
    bad = 0
    for metric in document.get("metrics") or []:
        unit = (metric.get("metadata") or {}).get("unit")
        if unit not in allowed:
            print(f"INVALID UNIT: {unit} ({metric.get('key')})")
            bad += 1
    if not bad:
        print("units OK")
    return 1 if bad else 0


def collect_feature_set_ids(node, found):
    """Walk the whole document: `featureSet` appears on groups, metrics and the python block."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "featureSet" and isinstance(value, str):
                found.add(value)
            else:
                collect_feature_set_ids(value, found)
    elif isinstance(node, list):
        for item in node:
            collect_feature_set_ids(item, found)


def check_feature_sets(ext):
    document = load_yaml(ext)
    problems = 0
    declared = set()
    collect_feature_set_ids(document, declared)
    # `default` is written only by the Python featureSets list; elsewhere it is expressed by omission.
    uses_python_list = "python" in document and "featureSets" in (document.get("python") or {})
    metadata_ids = {entry["id"] for entry in document.get("featureSetsMetadata") or []}
    if "default" in metadata_ids:
        print("FAIL: featureSetsMetadata names default; the default set has no entry")
        problems += 1
    if "default" in declared and not uses_python_list:
        print("FAIL: `featureSet: default` is expressed by omission")
        problems += 1
    declared.discard("default")
    for label, ids in (("MISSING METADATA", declared - metadata_ids), ("ORPHAN METADATA", metadata_ids - declared)):
        if ids:
            print(f"{label}: {sorted(ids)}")
            problems += 1
    if not problems:
        print("feature sets OK")
    return 1 if problems else 0


def check_scope(ext):
    document = load_yaml(ext)
    problems = 0
    for block in OUT_OF_SCOPE_BLOCKS:
        if block in document:
            print(f"FAIL: out-of-scope block `{block}:`")
            problems += 1
    for path in sorted(Path(ext).parent.rglob("*")):
        if path.is_file() and path.name not in DATASOURCE_STEP_FILES:
            print(f"FAIL: wrote artifact file {path.as_posix()}")
            problems += 1
    if not problems:
        print("scope OK")
    return 1 if problems else 0


def check_tokens(project):
    problems = 0
    for path in sorted(Path(project).rglob("*")):
        if not path.is_file() or path.suffix not in TOKEN_SUFFIXES or ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for token, pattern in TOKEN_PATTERNS.items():
            # `$ref` in activationSchema.json is JSON Schema, not a token; the patterns need `${` or `<%=`.
            for number, line in enumerate(text.splitlines(), 1):
                if pattern.search(line):
                    print(f"UNRENDERED {token}: {path.as_posix()}:{number}")
                    problems += 1
    if not problems:
        print("no unrendered tokens")
    return 1 if problems else 0


def check_python_block(ext, module):
    text = Path(ext).read_text(encoding="utf-8")
    problems = 0
    # A YAML parse silently keeps the last of two duplicate keys, so count the lines.
    block_count = len(re.findall(r"^python:", text, flags=re.MULTILINE))
    if block_count != 1:
        print(f"FAIL: {block_count} `python:` keys, expected 1")
        problems += 1
    python_block = (load_yaml(ext) or {}).get("python") or {}
    runtime = python_block.get("runtime") or {}
    if runtime.get("module") != module:
        print(f"FAIL: runtime.module is {runtime.get('module')!r}, expected {module!r}")
        problems += 1
    minimum = (runtime.get("version") or {}).get("min")
    if not isinstance(minimum, str):
        print(f"FAIL: runtime.version.min is {minimum!r}, expected a quoted string such as \"3.14\"")
        problems += 1
    if not problems:
        print("python block OK")
    return 1 if problems else 0


def check_python_module(ext_dir, module):
    project = Path(ext_dir).resolve().parent  # extension/ sits inside the project root
    problems = 0
    main_file = project / module / "__main__.py"
    try:
        py_compile.compile(str(main_file), doraise=True)
    except (py_compile.PyCompileError, OSError) as error:
        print(f"FAIL: {main_file.as_posix()}: {error}")
        return 1
    try:
        load_json(Path(ext_dir) / "activationSchema.json")
    except (OSError, ValueError) as error:
        print(f"FAIL: activationSchema.json: {error}")
        problems += 1
    calls = [n for n, line in enumerate(main_file.read_text(encoding="utf-8").splitlines(), 1) if "report_metric" in line]
    print("report_metric calls at lines: " + (", ".join(map(str, calls)) if calls else "none"))
    if not calls:
        problems += 1
    return 1 if problems else 0


def check_dashboard_nodes(ext_dir):
    root = Path(ext_dir)
    declared_types, declared_fields = set(), set()
    for pipeline in sorted(root.glob("openpipeline/*.pipeline.json")):
        processors = load_json(pipeline).get("smartscapeNodeExtraction", {}).get("processors", [])
        for processor in processors:
            node = processor.get("smartscapeNode", {})
            print(f"declared: {node.get('nodeType')} | {node.get('nodeIdFieldName')} | {pipeline.as_posix()}")
            declared_types.add(node.get("nodeType"))
            declared_fields.add(node.get("nodeIdFieldName"))
    referenced_types, referenced_fields = set(), set()
    problems = 0
    for dashboard in sorted(root.glob("documents/*.dashboard.json")):
        text = dashboard.read_text(encoding="utf-8")
        referenced_types.update(re.findall(r"smartscapeNodes +\\?\"?([A-Za-z0-9_]+)", text))
        referenced_fields.update(re.findall(r"dt\.smartscape\.[a-z0-9_]+", text))
    for node_type in sorted(referenced_types - declared_types):
        print(f"FAIL: dashboards reference node type {node_type}, not declared by a pipeline")
        problems += 1
    allowed_fields = declared_fields | {f"dt.smartscape.{t.lower()}" for t in declared_types if t}
    # dt.smartscape.k8s_* belongs to the built-in Kubernetes nodes, not to an extension pipeline.
    for field in sorted({f for f in referenced_fields - allowed_fields if not f.startswith("dt.smartscape.k8s_")}):
        print(f"FAIL: dashboards reference {field}, matching no nodeIdFieldName or lowercased nodeType")
        problems += 1
    if not problems:
        print("dashboard nodes OK")
    return 1 if problems else 0


CHECKS = {
    "parse": (check_parse, None),
    "root-keys": (check_root_keys, 2),
    "units": (check_units, 2),
    "feature-sets": (check_feature_sets, 1),
    "scope": (check_scope, 1),
    "tokens": (check_tokens, 1),
    "python-block": (check_python_block, 2),
    "python-module": (check_python_module, 2),
    "dashboard-nodes": (check_dashboard_nodes, 1),
}


def main(argv):
    if len(argv) < 2 or argv[1] not in CHECKS:
        usage_error(__doc__)
    function, arity = CHECKS[argv[1]]
    arguments = argv[2:]
    if arity is None:
        if not arguments:
            usage_error("parse needs at least one glob")
        return function(arguments)
    if len(arguments) != arity:
        usage_error(f"{argv[1]} takes {arity} argument(s)")
    try:
        return function(*arguments)
    except (OSError, ValueError, KeyError) as error:
        usage_error(f"cannot run {argv[1]}: {error}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
