# Build (phase 8)

Produces a signed extension bundle for a development tenant. Needs no tenant, only a certificate. Verification on a tenant is [phase 9](verify.md) and uses the bundle this phase writes.

Run it when the extension is ready and after each later change, not after every edit.

## Rules

- The built extension's name starts with `custom:`. A tenant rejects a locally signed extension under any other name. The project is never edited: the build runs in a staged copy.

- A locally signed build is for development tenants only. Never commit keys, certificates, `dist/` or any built zip.
- Never read, print or write a key, a passphrase or a token. Check that a key file exists; never open it.
- Say which checks did not run and why (no certificate, no `dt-sdk`).


## Ask once, before starting

- Certificate: the path to `developer.pem`. Default `~/.dynatrace/certificates/developer.pem`; if it does not exist, follow [certificates](build/certificates.md).
- Python extensions that must run on another operating system than this machine: the extra platforms to download wheels for.

## Steps

Paths are relative to the project root (the directory that holds `extension/`). `<skill-dir>` is this skill's absolute directory. Tool setup and command reference: [tooling](build/tooling.md).

1. **Offline checks.** `uv run <skill-dir>/scripts/check.py parse "extension/**/*.yaml" "extension/**/*.json"` and the schema validation from SKILL.md "Schemas". Stop on a failure.
2. **Stage.** `uv run <skill-dir>/scripts/bundle.py stage . <stage-dir>` with an empty `<stage-dir>` outside the project. It prints JSON with `project_name`, `built_name`, `version` and `renamed`. State the built name to the user.
3. **Build and sign in the stage directory.** `dt-sdk build <stage-dir> -k <path>/developer.pem`, adding `-e <platform>` once per extra platform (Python extensions). This downloads dependencies, assembles and signs. It prompts for nothing when the key has no passphrase; with a passphrase, ask the user to run the command themselves.
4. **Record.** `uv run <skill-dir>/scripts/bundle.py report . <stage-dir>/dist/<bundle>.zip --project-name <project_name> --tool "dt-sdk build" [--platform <p> ...] --key-path <path>`. It moves the bundle to `dist/`, removes older bundles and writes `dist/build-report.json`.
5. **Report** the bundle path, the built name, the version and what was skipped.

The signed bundle is named after the built name with `:` replaced by `_`, for example `custom_vinyl-cache-0.0.1.zip`. Read its path from `dist/build-report.json`; do not guess it.

## Build report

`dist/build-report.json`, written only by `bundle.py report`:

| Field | Content |
|---|---|
| `bundle` | Path of the signed zip, relative to the project |
| `project_name`, `built_name` | The descriptor's name, and the `custom:` name that was built |
| `version` | Version packaged in the bundle |
| `tool`, `platforms` | The command used and the extra platforms |
| `key_path` | Path of the signing key, never its contents |
| `built_at` | Timestamp |

Phase 9 refuses a bundle that fails `bundle.py check`: report or bundle missing, name or version differing from the report, or a project file changed after the build. Any of these means: run this phase again.

Errors from these steps: [build errors](build/errors.md).
