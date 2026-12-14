# Symbol Files and Stack Trace Deobfuscation

Minified JavaScript, React Native bundles, and release builds of Android and iOS apps report stack traces that point at obfuscated names, minified line/column positions, or raw memory addresses.
Dynatrace resolves them to source names and lines with symbol files you upload: JavaScript source maps, React Native Metro source maps, Android ProGuard/R8 `mapping.txt` files, and iOS/tvOS dSYM bundles.
This reference covers the Symbol Files Management API (upload, list, delete, pin) and how to diagnose a stack trace that is still obfuscated.
For querying the errors themselves, see [error-tracking.md](error-tracking.md) and [mobile-monitoring.md](mobile-monitoring.md#mobile-app-crashes--anr-analysis).

**API base path:** `/platform/rum/deobfuscation/v1` — OpenAPI spec at `/platform/rum/deobfuscation/v1/openapi.yaml` on your environment (`https://<env-id>.apps.dynatrace.com`).

## Contents

- [Before You Start](#before-you-start)
- [Three File Families, Three Identity Keys](#three-file-families-three-identity-keys)
- [Endpoints and Scopes](#endpoints-and-scopes)
- [Uploading](#uploading)
- [Listing and Pagination](#listing-and-pagination)
- [Deleting](#deleting)
- [Pinning](#pinning)
- [Quota](#quota)
- [Diagnosing Stack Traces That Are Still Obfuscated](#diagnosing-stack-traces-that-are-still-obfuscated)
- [Status Code Quick Reference](#status-code-quick-reference)

## Before You Start

**Prefer the build tooling for mobile.** For Android and iOS/tvOS the supported path is to upload as part of the build: the Dynatrace Gradle plugin (Android) and the Dynatrace Symbol Service (DSS) client or Xcode build phase (iOS/tvOS).
`GET /symbol-files/mobile/dtxdss-download` returns the current DSS client download URL as `{"dssClientUrl": "..."}`.
Use the raw API for mobile only when the tooling cannot be used — an unusual build system, a one-off backfill, or an audit of what is stored.
JavaScript and React Native source maps have no equivalent plugin, so the API is the normal path for them, usually from a CI job after each deploy.

**Authentication.** Every call needs a bearer token: a platform token or an OAuth2 client (client credentials flow) with the scopes in [Endpoints and Scopes](#endpoints-and-scopes).
Platform tokens: https://dt-url.net/platform-tokens. Request only the scopes the job needs — a CI job that uploads and pins does not need `delete`.

**Where to run calls.** Uploads send local build artefacts, so they run where those files are, typically in CI with any HTTP client that supports `multipart/form-data`.
Read-only calls (listing, quota, stack trace retrieval) also work from the Dynatrace JavaScript runtime with the caller's identity and a relative URL such as `/platform/rum/deobfuscation/v1/symbol-files/quota`.

**Availability.** If the capability is not available for the environment, calls fail with a message that says so — see [Status Code Quick Reference](#status-code-quick-reference).
No token change fixes these; contact Dynatrace support.

## Three File Families, Three Identity Keys

Addressing a file with the wrong key is the most common real-world failure. The three families do not share an addressing scheme.

| Family | Identity key | Platforms | Accepted files |
|--------|--------------|-----------|----------------|
| JavaScript (web) | `fileType` (path) + `minifiedJsFileUrl` (query, required) | Browser | `SOURCEMAP`: `.map`; `MINIFIED`: `.js`; `SOURCE`: `.js` or `.zip` |
| React Native | `dtRumAppId` / `bundleName` / `platform` / `fileName` / `bundleVersion` | `IOS`, `ANDROID` | Metro `.map` only |
| Mobile | `platform` / `dtRumAppId` / `packageName` / `versionCode` / `versionName` | `ANDROID`, `IOS`, `TVOS` | Android: ProGuard/R8 `mapping.txt`, plain or zipped; iOS/tvOS: zip containing the dSYM bundle |

Things to internalise:

- **JavaScript has no app ID and no version.** The URL of the minified file *is* the identity. Cache-busted file names mean every deploy creates new entries, which accumulate — periodic cleanup is normal (respect pins).
- **tvOS is a `platform` value on the mobile endpoints**, not a separate tree, and follows the iOS rules. React Native has no tvOS.
- **`dtRumAppId` is the Dynatrace RUM application ID**, not the package name or bundle identifier.
- **Mobile `versionCode` and `versionName` must match what the running app reports**, not a release tag or CI variable. A build tagged `v4.2.1` whose manifest says `4.2.1-rc3` must be uploaded as `4.2.1-rc3`. A mismatched key uploads fine, appears in the listing, and is never found at lookup time.

| Key part | Android | iOS / tvOS |
|----------|---------|------------|
| `packageName` | `applicationId` in `build.gradle` (or manifest `package`) | `CFBundleIdentifier` |
| `versionCode` | `android:versionCode` | `CFBundleVersion` |
| `versionName` | `android:versionName` | `CFBundleShortVersionString` |

## Endpoints and Scopes

All paths are relative to `/platform/rum/deobfuscation/v1`.

| Operation | Method and path | Scope |
|-----------|-----------------|-------|
| List JavaScript files (paginated) | `GET /symbol-files/js` | `deobfuscation:symbol-files:read` |
| List React Native files (paginated) | `GET /symbol-files/rn` | `deobfuscation:symbol-files:read` |
| List mobile files (all, unpaginated) | `GET /symbol-files/mobile` | `deobfuscation:symbol-files:read` |
| Storage quota | `GET /symbol-files/quota` | `deobfuscation:symbol-files:read` |
| DSS client download URL | `GET /symbol-files/mobile/dtxdss-download` | `deobfuscation:symbol-files:read` |
| Upload / delete JavaScript | `PUT` / `DELETE /symbol-files/js/{fileType}?minifiedJsFileUrl=...` | `write` / `delete` |
| Upload / delete React Native | `PUT` / `DELETE /symbol-files/rn/{dtRumAppId}/{bundleName}/{platform}/{fileName}/{bundleVersion}` | `write` / `delete` |
| Upload / delete mobile | `PUT` / `DELETE /symbol-files/mobile/{platform}/{dtRumAppId}/{packageName}/{versionCode}/{versionName}` | `write` / `delete` |
| Pin / unpin (any family) | `PUT` on the family's upload path plus `/pinned` | `deobfuscation:symbol-files:write` |
| Deobfuscated stack trace of an event | `GET /stacktraces/{eventId}?eventTime=...` | `storage:buckets:read` **and** `storage:user.events:read` |

`write` and `delete` abbreviate `deobfuscation:symbol-files:write` and `deobfuscation:symbol-files:delete`. Two scopes surprise people:

- **Pinning needs `write`, not `delete`.**
- **Stack trace retrieval needs the two Grail scopes**; no `deobfuscation:*` scope grants it, because the service reads the event from `user.events` on the caller's behalf.

## Uploading

Every upload is a `PUT` with `multipart/form-data` and exactly one part named `file`. Maximum 100 MB per file.
A `200` with an empty body means the file is stored and immediately usable — there is no asynchronous processing, job ID, or status endpoint.

```text
PUT /platform/rum/deobfuscation/v1/symbol-files/js/SOURCEMAP?minifiedJsFileUrl=https%3A%2F%2Fexample.com%2Fstatic%2Fmain.abc123.js
    multipart part "file": main.abc123.js.map

PUT /platform/rum/deobfuscation/v1/symbol-files/rn/<dtRumAppId>/index/ANDROID/main.jsbundle/1.0.0
    multipart part "file": index.android.bundle.map

PUT /platform/rum/deobfuscation/v1/symbol-files/mobile/ANDROID/<dtRumAppId>/com.example.app/1317/11.0.151
    multipart part "file": mapping.txt, part content type text/plain

PUT /platform/rum/deobfuscation/v1/symbol-files/mobile/IOS/<dtRumAppId>/com.example.app/42/11.0.151
    multipart part "file": MyApp.app.dSYM.zip, part content type application/zip
```

Validation rules per family:

| Family | What is validated | Rule |
|--------|-------------------|------|
| JavaScript | File extension against `fileType` | Case-sensitive (`App.JS` and `sourcemap` are rejected). An error listing `Allowed extensions: []` means the `fileType` itself is wrong, not the file |
| JavaScript | `minifiedJsFileUrl` | Required on upload, delete, **and** pin. URL-encode it; it must equal the script URL the browser loaded, hash included |
| React Native | File extension | `.map` only, case-sensitive; content type is ignored. `platform` must be `IOS` or `ANDROID` |
| Mobile | Content type of the `file` part | Android: `text/plain`, `application/zip`, `application/x-compressed`, `application/x-zip-compressed`. iOS/tvOS: the three zip types only. Matched exactly — `application/zip; charset=binary`, `Application/Zip`, or a part without a content type return `415`, so set it explicitly |
| Mobile | Zip content | A zip that looks like a source map is rejected with a hint to use the React Native endpoint |

Android: R8 output is not reproducible. Upload the mapping archived from the build that shipped; a mapping from a rebuild of the same version matches the key but maps names to the wrong originals.

## Listing and Pagination

The three list endpoints differ in shape — do not assume one generic response.

| Endpoint | Paginated | Array field | Entry fields |
|----------|-----------|-------------|--------------|
| `GET /symbol-files/js` | Yes | `jsMappingFiles` | `fileName`, `fileType`, `minifiedJsFileUrl`, `numberOfFiles`, `pinned`, `size`, `uploadTimestamp`, `zipped` |
| `GET /symbol-files/rn` | Yes | `mappingFiles` | `dtRumAppId`, `bundleName`, `platform`, `fileName`, `bundleVersion`, `metadata.pinned`, `metadata.storedSizeInBytes`, `metadata.uploadTimestampInMilliseconds` |
| `GET /symbol-files/mobile` | No (returns everything) | `symbolFiles` | `appId.id` (the RUM app ID), `appId.os` (the platform), `appId.packageName`, `appId.versionCode`, `appId.versionName`, `applicationName`, `pinned`, `size`, `uploadTimestamp` |

Sizes and timestamps are strings (bytes, epoch milliseconds). Paginated responses also return `totalCount` and `pageSize`.

Cursor rules for `js` and `rn`:

- `pageSize` is 1–100, default 50. Send it on the **first** request only.
- `nextPageKey` is present only while more pages exist; its absence ends the walk. Send it **alone** on follow-up requests — the first page size is kept.
- Sending both returns `400 "Parameters 'nextPageKey' and 'pageSize' cannot be used together"`.

There are no filter or search parameters on any list endpoint. To check whether one URL, app, or version has a file, walk **every** page of that family's list (follow `nextPageKey` until it is absent) and match the entry client-side: `minifiedJsFileUrl` for JavaScript, `dtRumAppId` plus `bundleName`/`bundleVersion` for React Native, `appId.*` for mobile. Stopping after the first page and finding nothing does not mean the file is missing — on a busy environment the JavaScript list alone can hold thousands of entries.

## Deleting

`DELETE` on the same path (and, for JavaScript, the same `fileType` and `minifiedJsFileUrl`) used for the upload. Success is `200` with an empty body.
`fileType` is validated only on upload, so a typo on delete fails as "not found" rather than "bad request".
For cleanup jobs, treat `404` as success (the goal is "not present") and skip entries with `pinned: true`.

## Pinning

Unpinned files can be deleted automatically when storage runs low. Pin every build that must stay symbolicatable — production releases and versions still in the field.
Files that resolved last month and no longer do were usually evicted because they were not pinned.

```text
PUT <family upload path>/pinned
Content-Type: application/json

{"pinned": true}
```

Use `{"pinned": false}` to unpin. `pinned` is required.
The three pin responses differ (mobile returns an empty body; React Native and JavaScript return entry metadata), so treat `200` as success and confirm the state by re-reading the family's list endpoint.

## Quota

`GET /symbol-files/quota` returns byte counts and a file count, all as strings: `storageQuota`, `usedStorage`, `availableStorage`, `fileCount`.

Treat **`availableStorage`** as the only signal. The other fields are not reliable: they need not add up (`storageQuota - usedStorage` can differ from `availableStorage`), and `fileCount` does not count every family. One live environment returned `usedStorage: "0"` and `fileCount: "0"` with `availableStorage: "4134078"`, while its JavaScript list alone reported `totalCount` 7,631. Do not derive the number of stored files from `fileCount`; take `totalCount` from each list endpoint instead.

Check `availableStorage` before concluding that a `413` means the file is too large — an exhausted quota returns `413` too. A value close to zero also explains unpinned files being evicted.

## Diagnosing Stack Traces That Are Still Obfuscated

Work the steps in order. Most failures here are silent: the upload returned `200` and the trace is still unreadable.

**The unit of work is a RUM event, never a bare stack trace.** The service reads the trace from the event's `exception.stack_trace` and uses the event's other properties to select the symbol file.
There is no endpoint that accepts a pasted trace. A trace from a support ticket, app store console, or third-party crash reporter that never reached Dynatrace cannot be resolved here — use the platform tools offline (R8 `retrace`, Apple `atos` / `symbolicatecrash`) with the same mapping file or dSYM.

### Step 1: Find the event

```dql
fetch user.events, from: now() - 2h
| filter characteristics.has_crash or characteristics.has_exception
| filter isNotNull(exception.stack_trace)
| fields start_time, id, frontend.name, os.name, app.version, app.short_version, exception.type, exception.message
| sort start_time desc
| limit 20
```

Keep `id` and `start_time` exactly as returned.

### Step 2: Retrieve the deobfuscated trace

```text
GET /platform/rum/deobfuscation/v1/stacktraces/<id>?eventTime=<start_time, URL-encoded>
```

- `eventTime` is required. Pass the event's `start_time` unchanged, as returned by DQL. The service looks the event up within about ±1 second of `eventTime`, so a value from a different event, a local time without its offset, or any other shift of more than a second returns `404 "No event was found for eventId ... and eventTime ..."`, which looks the same as a missing event. Rounding to the second stays inside the window.
- The response is `{"stackTrace": "...", "issues": [...]}`. **A `200` does not mean full success** — deobfuscation is best-effort, and what failed is listed in `issues`.
- `stackTrace` is **absent** (not empty) when the event has no `exception.stack_trace`.

### Step 3: Read `issues`

| `type` | Meaning | Fix |
|--------|---------|-----|
| `SYMBOL_FILE_NOT_FOUND` | A needed file is not stored under the key that was looked up | Read `details` (below), then Step 4 |
| `INVALID_SYMBOL_FILE` | A file is stored but unusable | Re-upload the correct artefact for that build to the correct endpoint |
| `INVALID_EVENT_PROPERTIES` | The event lacks the properties needed to pick a symbol file | Instrumentation problem — no upload helps |
| `STACKTRACE_TYPE_NOT_RECOGNIZED` | The technology could not be determined from the event | Unsupported technology or incomplete event |
| `INVALID_STACKTRACE` | The trace is malformed or truncated | Nothing to fix on the symbol-file side |
| `OTHER` | Anything else | Read `details` |

For `SYMBOL_FILE_NOT_FOUND`, the `details` prefix decides whether it matters. Do not infer it from which frames look unresolved.

| `details` starts with | Technology | Verdict |
|-----------------------|------------|---------|
| `Mapping file not found for file` | JavaScript / React Native, per script | **Often benign.** Vendor bundles, third-party scripts, and the Dynatrace RUM JavaScript have no uploaded map. Act only if it names your own chunk. The message contains the `minifiedFileUrl` that was looked up |
| `No matching symbol file for` | iOS / tvOS, per binary image | **Often benign** for system frameworks and third-party binaries. Act only if it names your app's binary |
| `Symbol file bundle not found for` | iOS / tvOS, whole build | **Real.** The dSYM bundle for that build is missing or mis-keyed |
| `Symbol file not found for` | Android | **Real.** Android resolves one mapping per event, so this always means the app's own mapping is missing or mis-keyed |

The mobile messages and the JavaScript message include the exact key the service searched for — use it in Step 4.

### Step 4: Compare the looked-up key with storage

List the family (see [Listing and Pagination](#listing-and-pagination)) and look for the *exact* key from the `details` message.

- **No entry for the app at all** — the file was never uploaded. Upload it, then pin it.
- **An entry with a different `versionCode` / `versionName`** (mobile) or `bundleName` / `fileName` / `bundleVersion` (React Native) — uploaded under the wrong key. Re-upload under the key from the message, then delete the wrong entry.
- **JavaScript: no entry for that URL** — the map was uploaded for a different URL (another hash, host, CDN path, or protocol). Upload it for the URL in the message.
- **Entry used to exist and is gone** — evicted because unpinned. Check [Quota](#quota), re-upload, and pin.

### Step 5: The key matches and frames are still wrong

- `INVALID_SYMBOL_FILE`: a corrupt or truncated upload, a zip without the expected content, or a file from a different build than its key says.
- Android frames resolve but every line number is `0`: the build strips line information. Keep it with `-keepattributes SourceFile,LineNumberTable` in the ProGuard/R8 rules, then rebuild and upload the new mapping.

Confirm a fix by retrieving the trace for an affected event again and checking that no `SYMBOL_FILE_NOT_FOUND` names your own code.

## Status Code Quick Reference

| Status | Where | Meaning |
|--------|-------|---------|
| `400` | All | Validation — the message is specific (extension, `fileType`, platform, pagination parameters, missing `file` part or `pinned` field) |
| `401` | All | Token missing, malformed, or not valid for this environment |
| `403` | All | Missing scope (see [Endpoints and Scopes](#endpoints-and-scopes)), or `"Tenant ... is not allowed to access the service"` — the service is not enabled for the environment; contact Dynatrace support |
| `404` | Symbol files | `"Symbol files management is not enabled"` — capability switched off for the environment (contact Dynatrace support); otherwise the file is not there |
| `404` | `/stacktraces` | No event for that `id` within about one second of `eventTime` — check the timestamp first |
| `413` | Uploads | File over 100 MB, **or** storage quota exhausted — the message tells which; check [Quota](#quota) |
| `415` | Mobile uploads | Content type of the `file` part not accepted for the platform (exact match) |
| `500` | All | Service fault — keep the response body (`error.code`, `error.message`) and the request time when contacting support |
| `501` | All | Declared on every operation: the operation is not implemented for this environment |
| `503` | `/stacktraces` | Service unavailable or overloaded. Wait for the number of seconds in `error.retryAfterSeconds` (when present) before retrying, and keep bulk retrieval to a few parallel requests. The API declares no `429` |
