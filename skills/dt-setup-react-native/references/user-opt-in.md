# User Opt-In & Privacy Options

Use this reference when `userOptIn: true` is present in `dynatrace.config.js`. With opt-in mode enabled, the SDK collects **no data** until the app explicitly grants consent via `applyUserPrivacyOptions(...)`.

- [Before Placing the Call](#before-placing-the-call)
- [Session Replay Consent](#session-replay-consent)
  - [Remove any existing `SessionReplay.configure(...)` call](#remove-any-existing-sessionreplayconfigure-call)
- [Placement Options](#placement-options)
- [Checking Current Privacy Options](#checking-current-privacy-options)
- [Updating Privacy Options at Runtime](#updating-privacy-options-at-runtime)
- [After Placing the Call](#after-placing-the-call)

## Before Placing the Call

Ask the user two questions:

**1. Which `DataCollectionLevel` do you want?**

| Level                              | What is collected                                                         |
| ---------------------------------- | ------------------------------------------------------------------------- |
| `DataCollectionLevel.UserBehavior` | Crashes, performance, and user behaviour (taps, navigation, interactions) |
| `DataCollectionLevel.Performance`  | Crashes and performance only — no user behaviour                          |
| `DataCollectionLevel.Off`          | Nothing — monitoring paused entirely                                      |

**2. Should crash reporting be opted in?**

The second argument to `UserPrivacyOptions` is `crashReportingOptedIn`. Default: `true` (crash reports sent). Set `false` to suppress crash reports.

## Session Replay Consent

**`userOptIn` vs `screenRecordOptedIn`:** `userOptIn: true` (build config / `withUserOptIn(true)`) turns on opt-in mode for the whole app, and Session Replay only works in that mode. `screenRecordOptedIn` is the Session Replay consent inside that mode: the third argument of `UserPrivacyOptions`, passed at runtime. Without `userOptIn: true` the flag is ignored.

**`screenRecordOptedIn` is mandatory for Session Replay.** It must be `true` for full Session Replay to record; if it is omitted (default `false`) or set to `false`, Session Replay does not record. Consent is given only through this flag, never through a `SessionReplay` runtime call.

If the user enabled Session Replay in Step 9, the call must therefore carry `screenRecordOptedIn: true`, and the level must be `DataCollectionLevel.UserBehavior` — replay does not record at `Performance`. If the user wants `Performance`, tell them replay will not record and ask whether to switch.

```ts
Dynatrace.applyUserPrivacyOptions(
  new UserPrivacyOptions(DataCollectionLevel.UserBehavior, true, true), // 3rd argument: screenRecordOptedIn
);
```

In a consent-screen flow, set the third argument from the user's actual choice, not a hardcoded `true`; `false` means no replay for that user. If Session Replay was not enabled, omit it (the default is `false`).

### Remove any existing `SessionReplay.configure(...)` call

`SessionReplay.configure(...)` is deprecated and has no effect. Never add it. If the app already contains a `SessionReplay.configure(...)` call, remove it, whatever its parameters (`enabled: true`, `enabled: false`, or anything else). Calling it with `enabled: false` does **not** disable Session Replay, so leaving it suggests a control that does not exist.

- If `SessionReplay` is no longer used in that file after removing the call, remove the unused `SessionReplay` import too (keep it if `setMaskingConfiguration` or other `SessionReplay` APIs are used). Exception: if the installed `@dynatrace/react-native-plugin` does not yet auto-load the replay package (see the `@dynatrace/react-native-session-replay` README), replace the import with the side-effect import `import '@dynatrace/react-native-session-replay';` in the entry file instead of deleting it, otherwise the package never loads.
- If a `useEffect` (or other wrapper) existed only for that call, remove it and its `useEffect` import if now unused.

## Placement Options

### Option 1 — User-facing consent screen (recommended for production)

Call `applyUserPrivacyOptions` when the user accepts your privacy policy or consent prompt.

```ts
import { Dynatrace, DataCollectionLevel, UserPrivacyOptions } from '@dynatrace/react-native-plugin';

Dynatrace.applyUserPrivacyOptions(
  new UserPrivacyOptions(DataCollectionLevel.UserBehavior, true),
);
```

Replace `DataCollectionLevel.UserBehavior` with `DataCollectionLevel.Performance` if chosen.
Replace `true` with `false` to suppress crash reporting.
If Session Replay is enabled, add `true` (or the user's choice) as the third argument, `screenRecordOptedIn` — without it Session Replay does not record.

### Option 2 — Root component `useEffect` (testing only)

```ts
import { useEffect } from 'react';
import { Dynatrace, DataCollectionLevel, UserPrivacyOptions } from '@dynatrace/react-native-plugin';

function App() {
  useEffect(() => {
    Dynatrace.applyUserPrivacyOptions(
      new UserPrivacyOptions(DataCollectionLevel.UserBehavior, true),
    );
  }, []);

  return /* ... */;
}
```

If Session Replay is enabled, pass `screenRecordOptedIn: true` as the third argument here as well.

⚠️ Option 2 silently opts in all users without consent. Use for local testing only — move to a proper consent flow before release.

## Checking Current Privacy Options

```ts
import { Dynatrace } from '@dynatrace/react-native-plugin';

Dynatrace.getUserPrivacyOptions().then((currentOptions) => {
  console.log(currentOptions.dataCollectionLevel);
  console.log(currentOptions.crashReportingOptedIn);
});
```

## Updating Privacy Options at Runtime

Options can be changed at any time (for example, when the user changes their consent in Settings):

```ts
import { Dynatrace, DataCollectionLevel, UserPrivacyOptions } from '@dynatrace/react-native-plugin';

// User revokes consent
Dynatrace.applyUserPrivacyOptions(
  new UserPrivacyOptions(DataCollectionLevel.Off, false),
);
```

## After Placing the Call

Apply the chosen placement to the relevant file. Confirm with the user which option they chose so it is reflected in the Step 11 summary.
