# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema>=4.18", "referencing", "pyyaml"]
# ///
"""Validate a YAML or JSON file against one of the extension schemas.

Usage:
    uv run <skill-dir>/scripts/validate.py <schema-dir> <schema-file> <instance> [--path KEY]

    <schema-dir>   directory printed by scripts/schema.py (dt-ext-schemas-<version>)
    <schema-file>  schema file name inside it, e.g. extension.schema.json
    <instance>     the .yaml / .yml / .json file to check
    --path KEY     validate only the top-level key KEY of the instance
                   (e.g. `topology`, `screens`, `alertTemplates`), for a block of
                   extension.yaml that has its own schema

Exit code 0 when the instance is valid, 1 when it is not, 2 on a usage or load error.
Every error is printed with the JSON path, so a failure names the key to fix.

The templated `name` / `version` of a legacy descriptor (`<%=...%>`) are reported as
errors; render them first or ignore those two lines.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft7Validator, validators
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7


SKIPPED = []


def _pattern(validator, pattern, instance, schema):
    r"""`pattern` that tolerates regex syntax Python's `re` lacks (\p{L}, \p{N}, ...).

    A pattern that cannot be compiled is skipped and counted, never reported as a pass.
    """
    if not validator.is_type(instance, "string"):
        return
    try:
        matched = re.search(pattern, instance)
    except re.error:
        SKIPPED.append(pattern)
        return
    if not matched:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


CheckedValidator = validators.extend(Draft7Validator, {"pattern": _pattern})


def load(path: Path):
    text = path.read_text(encoding="utf-8")
    return yaml.safe_load(text) if path.suffix in (".yaml", ".yml") else json.loads(text)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("schema_dir")
    ap.add_argument("schema_file")
    ap.add_argument("instance")
    ap.add_argument("--path", dest="sub", default=None)
    try:
        ns = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    sub = ns.sub
    schema_dir, schema_file, instance_file = Path(ns.schema_dir), ns.schema_file, Path(ns.instance)
    try:
        schema = json.loads((schema_dir / schema_file).read_text(encoding="utf-8"))
        instance = load(instance_file)
    except (OSError, ValueError, yaml.YAMLError) as e:
        print(f"cannot load: {e}")
        return 2
    if sub is not None:
        if not isinstance(instance, dict) or sub not in instance:
            print(f"key {sub!r} not found in {instance_file}")
            return 2
        instance = instance[sub]

    schema.pop("$schema", None)
    registry = Registry()
    for f in schema_dir.glob("*.json"):
        doc = json.loads(f.read_text(encoding="utf-8"))
        doc.pop("$schema", None)  # else jsonschema swaps our validator for the stock one on $ref
        registry = registry.with_resource(f.name, Resource.from_contents(doc, DRAFT7))
    validator = CheckedValidator(schema, registry=registry)
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    for e in errors:
        loc = "/".join(str(p) for p in e.absolute_path) or "<root>"
        print(f"{loc}: {e.message[:300]}")
    if SKIPPED:
        print(f"note: {len(SKIPPED)} pattern check(s) skipped (regex syntax Python lacks, e.g. a Unicode property class); "
              "a pass is therefore not a full validation")
    print(f"{len(errors)} error(s)" if errors else "valid")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
