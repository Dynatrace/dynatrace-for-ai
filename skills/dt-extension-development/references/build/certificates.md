# Certificates for signing

A tenant runs only signed extensions. For development you sign with your own certificate authority (CA) and a developer certificate, and the tenant must trust the CA.

## Files

| File | Holds | Rule |
|---|---|---|
| `ca.pem` | CA certificate, public | Upload to the tenant (below) |
| `ca.key` | CA private key | Keep private; the build does not need it |
| `developer.pem` | Developer certificate and key in one file | Passed to the build as the signing key |

`dt-extensions-sdk` 1.11.3 writes them to `~/.dynatrace/certificates`. Older versions used other folders, so always pass the key path to the build explicitly. Never open or print these files, and never commit keys or certificates: keep them outside the repository (the scaffold `.gitignore` also ignores `secrets/`, `*.pem` and `*.key`).

## Generate

`dt-sdk gencerts` prompts for passphrases, so the agent cannot run it. Ask the user to run it in their terminal (in Claude Code, `! dt-sdk gencerts`), then confirm the files exist with a listing. Do not pass passphrases on the command line.

## Make the tenant trust the CA

1. In the tenant's credential vault add a credential of type **Public certificate** with the **Extension validation** scope, using `ca.pem`.
2. Extensions that run on an ActiveGate or OneAgent also need `ca.pem` on that host, in the extension certificate folder (Linux default per the Dynatrace documentation: `/var/lib/dynatrace/remotepluginmodule/agent/conf/certificates/`), readable by the service user. See the Dynatrace documentation "Sign extensions" for the file name and the Windows path. This phase and a validate or upload do not need it; running the extension does.

Both steps change the tenant, so the user does them or approves them. A rebuild is needed after any certificate change.

Symptom of a missing or mismatched CA: `Extension signature is not valid`, see [verify errors](../verify/errors.md).
