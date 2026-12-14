#!/usr/bin/env python3
"""Download and locate the Dynatrace extension JSON schemas used for validation.

Schemas are stored in a temp directory keyed by version: <tmp>/dt-ext-schemas-<version>.

  schema.py --check --version 1.345.0   report whether a complete bundle is present (offline)
  schema.py --version 1.345.0           download that release (latest if omitted); skipped if complete

A bundle is complete when the directory holds every file in REQUIRED_SCHEMAS. A download goes
to a temporary directory and is renamed into place only when complete, so an interrupted run
never leaves a partial bundle that reports as found.

Only the standard library is required. Set GITHUB_TOKEN to avoid API rate limits.
"""
import argparse
import json
import os
import re
import shutil
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from tempfile import gettempdir, mkdtemp

SCHEMA_REPO_URL = "https://api.github.com/repos/dynatrace-extensions/extensions-schemas"
SCREEN_SCHEMA_URL = "https://raw.githubusercontent.com/dynatrace-extensions/dynatrace-extensions-vscode/refs/heads/main/src/assets/jsonSchemas/screens"
SCREEN_SCHEMAS = [
    "entityDetailsDefinition.schema.json",
    "entityDetailsInjection.schema.json",
    "invExDefinition.schema.json",
    "invExInjection.schema.json",
]
VERSION_PATTERN = re.compile(r"^1\.(?P<ver>\d{3})\.0$")
# Schemas the skill's checks read; a bundle without all of them is incomplete.
REQUIRED_SCHEMAS = [
    "extension.schema.json",
    "metric.metadata.schema.json",
    "alert.templates.schema.json",
    "openpipeline.pipeline.schema.json",
    "openpipeline.source.schema.json",
    *SCREEN_SCHEMAS,
]


@dataclass
class AssetStub:
    name: str
    url: str


def fetch_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "dt-ext-schema"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def get_latest_release() -> dict:
    return fetch_json(f"{SCHEMA_REPO_URL}/releases/latest")


def get_release(version: str) -> dict:
    return fetch_json(f"{SCHEMA_REPO_URL}/releases/tags/{version}")


def validate_version_format(version: str) -> "re.Match":
    """The version must match 1.NNN.0. Offline: no release lookup."""
    match = VERSION_PATTERN.match(version)
    if match is None:
        raise ValueError("The provided schema version does not follow the proper format. i.e. 1.345.0")
    return match


def validate_version(version: str) -> None:
    """The version must match 1.NNN.0 and not exceed the latest release (needs the network)."""
    match = validate_version_format(version)
    latest = get_latest_release()["name"]
    if int(match.group("ver")) > int(VERSION_PATTERN.match(latest).group("ver")):
        raise ValueError(f"The provided schema version cannot be higher than the latest schema version of {latest}")


def schema_dir_for(version: str) -> Path:
    return Path(gettempdir()) / f"dt-ext-schemas-{version}"


def extract_assets(release: dict) -> list[AssetStub]:
    return [AssetStub(a.get("name"), a.get("browser_download_url")) for a in release.get("assets", [])]


def write_schema(name: str, directory: Path, content: dict) -> None:
    (directory / name).write_text(json.dumps(content))


def missing_schemas(directory: Path) -> list[str]:
    """Names from REQUIRED_SCHEMAS that are absent from the directory (all of them if it does not exist)."""
    return [name for name in REQUIRED_SCHEMAS if not (directory / name).is_file()]


def download_bundle(release: dict) -> Path:
    """Download into a temporary directory, then rename it to the final directory once complete."""
    final_dir = schema_dir_for(release["name"])
    staging_dir = Path(mkdtemp(prefix=f"{final_dir.name}.partial-", dir=gettempdir()))
    try:
        for asset in extract_assets(release):
            if asset.name and asset.name.endswith(".json"):  # a non-JSON release asset is not a schema
                write_schema(asset.name, staging_dir, fetch_json(asset.url))
        for name in SCREEN_SCHEMAS:
            write_schema(name, staging_dir, fetch_json(f"{SCREEN_SCHEMA_URL}/{name}"))
        missing = missing_schemas(staging_dir)
        if missing:
            raise ValueError(f"release {release['name']} lacks required schemas: {', '.join(missing)}")
        if final_dir.exists():
            shutil.rmtree(final_dir)  # replace an incomplete bundle
        staging_dir.rename(final_dir)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    return final_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", help="Schema version, e.g. 1.345.0 (latest release if omitted)")
    parser.add_argument("--check", action="store_true", help="Only report whether a complete bundle is present")
    args = parser.parse_args()

    try:
        if args.check:
            if args.version is None:
                raise ValueError("--check needs --version (it does not look up the latest release)")
            validate_version_format(args.version)  # offline: a check never calls the API
            path = schema_dir_for(args.version)
            missing = missing_schemas(path)
            if not missing:
                print(f"The schemas for version {args.version} can be found at: {path.as_posix()}")
            else:
                detail = "incomplete, missing " + ", ".join(missing) if path.exists() else "no directory"
                print(f"The schemas for version {args.version} cannot be found ({detail})")
            return

        if args.version is not None:
            validate_version(args.version)
        release = get_release(args.version) if args.version else get_latest_release()
        if not missing_schemas(schema_dir_for(release["name"])):
            return  # already complete
        download_bundle(release)
    except (ValueError, OSError) as error:
        sys.exit(f"schema.py: {error}")


if __name__ == "__main__":
    main()
