# Verify errors

Each entry was observed on a tenant with `dt-extensions-sdk` (`400` responses from validate or upload). An error not listed here is not yet catalogued: report the message as it is and do not guess a cause. Errors that appear only after a configuration runs (status, logs, connection failures, hosts or ActiveGates unable to run the extension) are not covered yet.

| Message | Cause | Check | Fix |
|---|---|---|---|
| `Extension signature is not valid` | The tenant does not trust the CA that issued the signing certificate | The CA is not in the credential vault, or `developer.pem` was issued by a different CA than the one uploaded | Upload the matching `ca.pem` ([certificates](../build/certificates.md)), then rebuild and sign again |
| ``Custom extension must have `custom:` name prefix`` | The bundle's name does not start with `custom:` | Built name in `dist/build-report.json` | Build through the stage step ([build](../build.md)) |
| `Extension validation error` with `constraintViolations` (a `path` and a `message`, for example `property 'x' is not defined in the schema`) | The descriptor breaks the extension schema | The `path` names the location | Fix the descriptor, run the phase 8 checks, build again |
| `Failed to import extension: <name> version: <v> already exists` | That version is already on the tenant | `dtctl get extension <name>` | Ask the user for a new version; do not edit it yourself |
| `Extension versions quantity limit of 10 reached. Remove oldest versions to upload new one.` | The tenant keeps at most 10 versions of one extension; validate fails too | `dtctl get extension <name>` lists them | Ask the user which old versions to delete ([deploy](deploy.md#removing-a-test-upload)); never delete one yourself. Do not delete the active version |

## Not an error at upload

A `minDynatraceVersion` or `minEECVersion` higher than the tenant supports passes validate and upload. A newer requirement only shows up later, so a successful upload does not prove the tenant can run the extension.
