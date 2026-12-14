# Deploy details

## Token scopes

| Operation | Platform token (`DT_PLATFORM_TOKEN`) | Classic token (`DT_API_TOKEN`) |
|---|---|---|
| Validate, upload | `extensions:definitions:write` | `extensions.write` |
| Set the active version (`--active`) | `extensions:definitions:write` | `extensionEnvironment.write` |

`dtctl` uses its own login, so listing needs no token scope here.

The SDK treats a tenant URL containing `.apps.dynatrace` as a platform tenant and then requires the platform token; an API token is refused there.

## Checks that need nothing from the tenant

`bundle.py check` and the phase 8 offline checks. Run them even when no tenant is available.

## Removing a test upload

`dtctl` cannot delete an extension and the SDK has no delete command. Removing a version is a request to the platform API, one version at a time, with a token that can write extensions: `DELETE <DT_API_URL>/platform/extensions/v2/extensions/<name URL-encoded>/<version>`. Do it only when the user asks, name the exact extension and versions first, and never remove one the user did not create for testing.

## Naming on the tenant

The uploaded name is the `custom:` name from the build report. Anything that embeds the extension name (configurations, queries filtering on it) uses that name, not the project's.
