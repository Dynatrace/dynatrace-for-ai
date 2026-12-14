# Verify (phase 9)

Validates the signed bundle from [phase 8](build.md) on a development tenant, uploads it, and confirms it is there. It never builds, signs or edits the bundle or the descriptor.

## Levels

- **Light (default):** validate, upload, confirm.
- **Full:** also deploy a configuration and check status, logs and data. Not available yet: say so if the user asks, and stop at light.

State the level reached and every check that did not run, with the missing prerequisite (no bundle, no tenant variables, no `dtctl` context). Without a tenant, phase 8 is still complete and this phase is reported as not run.

## Preconditions

Run `uv run <skill-dir>/scripts/bundle.py check .` first. If it prints anything but `ok`, stop, give its lines to the user and run [phase 8](build.md) again. Do not upload a bundle that fails the check.

Then check, without printing values, that the variables for the tenant type are set ([tooling](build/tooling.md#environment)). Ask once:

- **Tenant:** show the host name from `DT_API_URL` and get confirmation before any upload. Never default a tenant.
- **Level:** light unless the user asks for more.

## Steps

Before step 1, confirm `dt-sdk` is the version from [tooling](build/tooling.md): `dt-sdk upload --help` must list `--active` (1.11.1 or newer). An older `dt-sdk` earlier on PATH lacks it, and on a platform tenant it sends requests to the wrong domain (404 on `/api/v2/extensions`) or passes the URL where the token belongs.

Never show the raw output of `dt-sdk upload`: a failure traceback can print the token. Pipe both streams through the redaction filter, which replaces the value of every set tenant variable (`DT_PLATFORM_TOKEN`, `DT_API_TOKEN`) with `<redacted>` and writes nothing to disk:

```
dt-sdk upload <bundle> --validate 2>&1 | uv run <skill-dir>/scripts/bundle.py redact
```

The pipe hides `dt-sdk`'s exit code. Run it with `set -o pipefail` (or read `${PIPESTATUS[0]}`) and treat a non-zero code as a failed upload. If a token still appears in output, tell the user to rotate it.

1. `dt-sdk upload <bundle> --validate` (bundle path from `dist/build-report.json`). Nothing changes on the tenant. On failure see [errors](verify/errors.md); do not upload.
2. `dt-sdk upload <bundle> --active 2>&1 | uv run <skill-dir>/scripts/bundle.py redact`, with the same exit-code handling. Versions cannot be overwritten: a second upload of the same version fails. If it does, report it and ask the user for the version bump; never edit the version to make an upload pass.
3. `dtctl get extension <built_name>` lists the uploaded versions; the version is available through the API almost immediately. Do not use `dtctl get extensions`, which returns only the first page. If the version is missing, check again after a few seconds, then report the issue.
4. Report: tenant host, the name that was uploaded (the `custom:` name), version, level, and what was skipped.

Activation: an uploaded version is inactive and the extension is not usable on the tenant until one is active, so every upload passes `--active`. Tell the user that the uploaded version became the active one and changes what the environment runs. If the user wants to keep the current active version, upload without `--active`. An already-uploaded version cannot be activated by re-uploading (`version already exists`); it needs a version bump and a new upload with `--active`. `dtctl` cannot activate.

Uploaded versions stay on the tenant. Deleting one is the user's decision: [deploy](verify/deploy.md#removing-a-test-upload).

## Secrets

Never read, print or write token values. Activation files are never opened for their secret fields. Once an extension is deployed, secrets belong in the tenant's credential vault; a local run cannot resolve vault references, so say so instead of reporting a failure.

