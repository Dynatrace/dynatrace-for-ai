#!/usr/bin/env python3
"""Create a Dynatrace extension project from a plan's confirmed inputs.

Renders the template layers for the chosen extension type into the target
directory (created if missing). Nothing is written if any destination file
already exists, unless --overwrite is passed.

Optional overlay: if `internal/scaffold_overlay.py` exists next to this file it
is imported and may add extension types, CLI flags, template layers and
template fields. Without it this script is fully self-contained. Overlay hook
interface (all hooks optional):

    EXTENSION_TYPES: list[str]                 extra --extension_type values
    add_arguments(parser)                      register extra CLI flags
    validate(args)                             raise ValueError on bad input
    datasource(args) -> str                    datasource value for an overlay type
    template_fields(args, fields) -> dict      extra or overriding ${...} fields
    layers(args, core_layers) -> list[Layer]   final layer list (default: core_layers)
    empty_dirs(args) -> list[str]              directories to create empty
    existing_files(args) -> dict[str, str]     files that may already exist, by relative path: "keep" leaves
                                               an existing file as it is, "replace" overwrites it; neither is
                                               a collision (the tree still lists them)
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from string import Template

SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATES = SCRIPT_DIR / "templates"
OVERLAY_PATH = SCRIPT_DIR / "internal" / "scaffold_overlay.py"
SCHEMA_RELEASES_URL = "https://api.github.com/repos/dynatrace-extensions/extensions-schemas/releases/latest"
VERSION_PATTERN = re.compile(r"^1\.(?P<ver>\d{3})\.0$")
APPEND_SUFFIX = ".append"  # template "x.append" is appended to destination "x"

DECLARATIVE_DATASOURCES = ["jdbc", "jmx", "pmi", "prometheus", "snmp", "sql", "wmi"]
CORE_TYPES = ["declarative", "metadata", "python"]


@dataclass
class Layer:
    """A template directory rendered into the project.

    source:  template directory; its relative paths are the destination paths
    dest:    sub-directory of the project the layer is rendered into
    exclude: relative paths (posix) of template files to skip
    """
    source: Path
    dest: str = ""
    exclude: tuple = ()


@dataclass
class PlannedFile:
    source: Path
    destination: Path
    append: bool


def load_overlay():
    """Import internal/scaffold_overlay.py if present, else return None."""
    if not OVERLAY_PATH.is_file():
        return None
    # The overlay imports `Layer` from this module; expose it under its module name.
    sys.modules.setdefault("scaffold", sys.modules[__name__])
    spec = importlib.util.spec_from_file_location("scaffold_overlay", OVERLAY_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def call_hook(overlay, name, *args, default=None):
    hook = getattr(overlay, name, None) if overlay else None
    return hook(*args) if hook else default


def fail(message: str):
    sys.exit(f"scaffold.py: {message}")


# ---------------------------------------------------------------- schema version

def latest_schema_version() -> str:
    request = urllib.request.Request(SCHEMA_RELEASES_URL, headers={"User-Agent": "dt-extension-development"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["name"]


def resolve_schema_version(requested: str | None) -> str:
    """Return the version to pin: the requested one if valid, else the latest release."""
    if requested is None:
        return latest_schema_version()
    match = VERSION_PATTERN.match(requested)
    if match is None:
        fail("schema version must look like 1.345.0")
    latest = latest_schema_version()
    if int(match.group("ver")) > int(VERSION_PATTERN.match(latest).group("ver")):
        fail(f"schema version cannot be higher than the latest release {latest}")
    return requested


# ---------------------------------------------------------------- planning

def core_layers(extension_type: str) -> list[Layer]:
    layers = [Layer(TEMPLATES / "common")]
    if extension_type == "python":
        layers.append(Layer(TEMPLATES / "python"))
    return layers


def plan_files(layers: list[Layer], project_dir: Path, fields: dict) -> list[PlannedFile]:
    """Map every template file to its destination; ${name} in paths is substituted."""
    planned = []
    for layer in layers:
        for source in sorted(p for p in layer.source.rglob("*") if p.is_file()):
            relative = source.relative_to(layer.source).as_posix()
            if relative in layer.exclude:
                continue
            relative = Template(relative).safe_substitute(fields)
            append = relative.endswith(APPEND_SUFFIX)
            if append:
                relative = relative[: -len(APPEND_SUFFIX)]
            planned.append(PlannedFile(source, project_dir / layer.dest / relative, append))
    return planned


def render_tree(files: list[Path], empty_dirs: list[Path], project_dir: Path) -> str:
    """Fenced text tree of the project, built from the planned destinations."""
    root: dict = {}  # name -> dict (directory) or None (file)
    for path, is_dir in [*((f, False) for f in files), *((d, True) for d in empty_dirs)]:
        node = root
        parts = path.relative_to(project_dir).parts
        for index, part in enumerate(parts):
            last = index == len(parts) - 1
            node = node.setdefault(part, {} if (is_dir or not last) else None)

    lines = ["```", "ROOT"]

    def walk(node: dict, prefix: str):
        # directories first, then files, each alphabetical
        entries = sorted(node.items(), key=lambda item: (item[1] is None, item[0]))
        for index, (name, children) in enumerate(entries):
            last = index == len(entries) - 1
            lines.append(f"{prefix}{'└─── ' if last else '├─── '}{name}{'' if children is None else '/'}")
            if children is not None:
                walk(children, prefix + ("     " if last else "│    "))

    walk(root, "")
    lines.append("```")
    return "\n".join(lines)


# ---------------------------------------------------------------- rendering

def render(planned: list[PlannedFile], empty_dirs: list[Path], fields: dict, keep: set[Path] = frozenset()):
    """Write files. safe_substitute never raises, so unknown ${...} stay in place. Existing `keep` files stay."""
    for entry in planned:
        if entry.destination in keep and entry.destination.exists():
            continue
        entry.destination.parent.mkdir(parents=True, exist_ok=True)
        text = Template(entry.source.read_text(encoding="utf-8")).safe_substitute(fields)
        if entry.append:
            # Appended fragment (e.g. the python: block) goes after the existing content.
            existing = entry.destination.read_text(encoding="utf-8") if entry.destination.exists() else ""
            text = existing.rstrip("\n") + "\n\n" + text
        entry.destination.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    for directory in empty_dirs:
        directory.mkdir(parents=True, exist_ok=True)


def find_collisions(planned: list[PlannedFile], empty_dirs: list[Path], tolerated: set[Path] = frozenset()) -> list[Path]:
    """Existing destinations that rendering would clobber.

    An append target is only a collision if it pre-exists and is not itself
    written by an earlier template in this run. `tolerated` destinations never collide.
    """
    written_here = {p.destination for p in planned if not p.append}
    collisions = {p.destination for p in planned if p.destination not in tolerated and p.destination.exists() and (not p.append or p.destination not in written_here)}
    collisions |= {d for d in empty_dirs if d.exists() and any(d.iterdir())}
    return sorted(collisions)


# ---------------------------------------------------------------- main

def build_parser(overlay) -> argparse.ArgumentParser:
    types = CORE_TYPES + list(getattr(overlay, "EXTENSION_TYPES", []))
    parser = argparse.ArgumentParser(description="Scaffold a Dynatrace extension project.")
    parser.add_argument("extension_dir", help="Project directory; created if missing")
    parser.add_argument("--extension_id", required=True, help="e.g. custom:vinyl-cache")
    parser.add_argument("--extension_description", required=True, help="One-line description (README)")
    parser.add_argument("--extension_type", required=True, choices=types)
    parser.add_argument("--title", required=True, help="Display name (title keyword)")
    parser.add_argument("--category", required=True, help="category keyword")
    parser.add_argument("--tech", required=True, help="tech keyword")
    parser.add_argument("--vendor", required=True, help="vendor keyword")
    parser.add_argument("--schema_version", help="e.g. 1.345.0; latest release if omitted")
    parser.add_argument("--datasource", choices=DECLARATIVE_DATASOURCES, help="Required for declarative")
    parser.add_argument("--module_name", help="Required for python (underscores, no hyphens)")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing files instead of aborting")
    call_hook(overlay, "add_arguments", parser)
    return parser


CUSTOM_PREFIX = "custom:"
DYNATRACE_PREFIX = "com.dynatrace.extension."
# Any id that is a valid Dynatrace metric-ingestion dimension key: lowercase letters, digits, hyphens, periods,
# colons and underscores. Case is not folded, so uppercase is rejected instead of silently changing the id.
EXTENSION_ID_PATTERN = r"[a-z0-9_][a-z0-9_.:-]*"


def id_prefixes(overlay) -> tuple:
    """Prefixes an extension id may start with. `custom:` is the only name a tenant accepts for a locally signed
    extension; `com.dynatrace.extension.` is accepted for Dynatrace-owned projects, and the build stage renames it."""
    return tuple(call_hook(overlay, "id_prefixes", default=(CUSTOM_PREFIX, DYNATRACE_PREFIX)))


def project_name(extension_id: str, prefixes: tuple) -> str:
    """The id's last segment without its prefix: `custom:foo` -> `foo`, `com.dynatrace.extension.foo` -> `foo`."""
    for prefix in prefixes:
        if extension_id.startswith(prefix):
            return extension_id[len(prefix):]
    return extension_id


def validate_extension_id(extension_id: str, overlay):
    """Any id of valid dimension-key characters, unless the overlay requires specific prefixes (internal projects)."""
    required = call_hook(overlay, "id_prefixes")
    if required:
        if not any(re.fullmatch(re.escape(prefix) + EXTENSION_ID_PATTERN, extension_id) for prefix in required):
            fail(f"--extension_id must be {' or '.join(p + '<technology>' for p in required)} "
                 "(lowercase letters, digits, hyphens, periods, colons and underscores after the prefix)")
    elif not re.fullmatch(EXTENSION_ID_PATTERN, extension_id):
        fail("--extension_id may only contain lowercase letters, digits, hyphens, periods, colons and underscores, "
             "for example custom:vinyl-cache")


def validate(args, overlay):
    validate_extension_id(args.extension_id, overlay)
    if not args.extension_id.startswith(CUSTOM_PREFIX):
        print(f"scaffold.py: note: a tenant accepts a locally built extension only as `{CUSTOM_PREFIX}<technology>`; "
              f"the build phase stages {args.extension_id} under that name and verification reports any other name.",
              file=sys.stderr)
    if args.extension_type == "declarative" and not args.datasource:
        fail("--datasource is required for declarative extensions")
    if args.extension_type in ("metadata", "python") and args.datasource:
        fail(f"--datasource must be omitted for {args.extension_type} extensions")
    if args.extension_type == "python":
        if not args.module_name:
            fail("--module_name is required for python extensions")
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", args.module_name):
            fail("--module_name must be a lowercase python identifier (underscores, no hyphens)")
    try:
        call_hook(overlay, "validate", args)
    except ValueError as error:
        fail(str(error))


def resolve_datasource(args, overlay) -> str:
    if args.extension_type == "declarative":
        return args.datasource
    if args.extension_type in ("python", "metadata"):
        return args.extension_type
    return call_hook(overlay, "datasource", args, default="")


def main():
    overlay = load_overlay()
    args = build_parser(overlay).parse_args()
    validate(args, overlay)

    project_dir = Path(args.extension_dir).resolve()
    fields = {
        "extension_id": args.extension_id,
        "extension_name": args.title,
        "raw_extension_description": args.extension_description,
        # escaped for embedding in quoted YAML values
        "extension_description": args.extension_description.replace("\\", "\\\\").replace('"', '\\"'),
        # keywords are lowercase by convention
        "title": args.title.lower(),
        "category": args.category.lower(),
        "tech": args.tech.lower(),
        "vendor": args.vendor.lower(),
        "datasource": resolve_datasource(args, overlay),
        "module_name": args.module_name or "",
        "project_name": project_name(args.extension_id, id_prefixes(overlay)),
    }
    try:
        fields["schema_version"] = resolve_schema_version(args.schema_version)
    except OSError as error:
        fail(f"could not reach the schema release API ({error}); retry")
    fields.update(call_hook(overlay, "template_fields", args, fields, default={}))

    default_layers = core_layers(args.extension_type)
    layers = call_hook(overlay, "layers", args, default_layers, default=default_layers)
    empty_dirs = [project_dir / d for d in call_hook(overlay, "empty_dirs", args, default=[])]

    # Plan first so the README can embed a tree of exactly what will be written.
    planned = plan_files(layers, project_dir, fields)
    fields["project_tree"] = render_tree(sorted({p.destination for p in planned}), empty_dirs, project_dir)

    existing = call_hook(overlay, "existing_files", args, default={})
    keep = {project_dir / path for path, action in existing.items() if action == "keep"}
    tolerated = {project_dir / path for path in existing}
    collisions = [] if args.overwrite else find_collisions(planned, empty_dirs, tolerated)
    if collisions:
        listing = "\n  ".join(path.relative_to(project_dir).as_posix() for path in collisions)
        fail(f"refusing to overwrite existing files (nothing written):\n  {listing}")

    project_dir.mkdir(parents=True, exist_ok=True)
    render(planned, empty_dirs, fields, keep)
    print(f"Scaffolded {args.extension_type} extension in {project_dir.as_posix()} (schema {fields['schema_version']})")


if __name__ == "__main__":
    main()
