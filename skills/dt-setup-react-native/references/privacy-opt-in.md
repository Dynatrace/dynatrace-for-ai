# User Opt-In & Privacy Options

Use this reference when `userOptIn: true` is present in `dynatrace.config.js`. With opt-in mode enabled, the SDK collects **no data** until the app explicitly grants consent via `applyUserPrivacyOptions(...)`.

- [Before Placing the Call](#before-placing-the-call)
- [Session Replay Consent](#session-replay-consent)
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

If the user enabled Session Replay in Phase 2, the call must therefore carry `screenRecordOptedIn: true`, and the level must be `DataCollectionLevel.UserBehavior` — replay does not record at `Performance`. If the user wants `Performance`, tell them replay will not record and ask whether to switch.

```ts
Dynatrace.applyUserPrivacyOptions(
  new UserPrivacyOptions(DataCollectionLevel.UserBehavior, true, true), // 3rd argument: screenRecordOptedIn
);
```

In a consent-screen flow, set the third argument from the user's actual choice, not a hardcoded `true`; `false` means no replay for that user. If Session Replay was not enabled, omit it (the default is `false`).

`SessionReplay.configure(...)` is deprecated and has no effect. Never add it.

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

Apply the chosen placement to the relevant file. Confirm with the user which option they chose so it is reflected in the Phase 7 summary.
