# User Opt-In & Privacy Options

Use this reference when `userOptIn: true` is present in `dynatrace.config.yaml`. With opt-in mode enabled, the SDK collects **no data** until the app explicitly grants consent via `applyUserPrivacyOptions(...)`: until then the data collection level is `Off` and crash reporting is off.

`applyUserPrivacyOptions(...)` only takes effect in opt-in mode. Opt-in mode needs both `userOptIn` in `dynatrace.config.yaml` and **Enable user opt-in mode** in the app's data privacy settings in the Dynatrace tenant (Experience Vitals → Mobile → [Your App] → Settings → Data Privacy).

## Before Placing the Call

The customer decides the privacy settings, not the skill. Ask the user both questions in one message, unless they already answered them in their request. Do not pick a level or a crash reporting value yourself.

**1. Which `DataCollectionLevel` do you want?**

| Level | What is collected |
|---|---|
| `DataCollectionLevel.UserBehavior` | Crashes, performance, and user behaviour (taps, navigation, interactions) |
| `DataCollectionLevel.Performance` | Crashes and performance only — no user behaviour |
| `DataCollectionLevel.Off` | No performance or user behaviour data. Crash reports are still sent if crash reporting is opted in |

Crash reporting is a separate consent: with `Off`, nothing is sent only if crash reporting is also `false`.

**2. Should crash reporting be opted in?**

The second argument to `UserPrivacyOptions` is `crashReportingOptedIn`: `true` sends crash reports, `false` suppresses them. Write the user's answer, not a default.

## Session Replay Consent

If the user enabled Session Replay in Phase 2, the call must also carry `screenRecordOptedIn`, and the level must be `DataCollectionLevel.UserBehavior` — replay does not record at `Performance` or `Off`. If the user wants `Performance` or `Off`, tell them replay will not record and ask whether to switch.

```dart
Dynatrace().applyUserPrivacyOptions(
  UserPrivacyOptions(DataCollectionLevel.UserBehavior, true, screenRecordOptedIn: true),
);
```

In a consent-screen flow, set `screenRecordOptedIn` from the user's actual choice, not a hardcoded `true`. If Session Replay was not enabled, omit the parameter.

## Placement Options

### Option 1 — User-facing consent screen (recommended for production)

Call `applyUserPrivacyOptions` when the user accepts your privacy policy or consent prompt.

```dart
Dynatrace().applyUserPrivacyOptions(
  UserPrivacyOptions(DataCollectionLevel.UserBehavior, true),
);
```

Replace `DataCollectionLevel.UserBehavior` with `DataCollectionLevel.Performance` or `DataCollectionLevel.Off` if chosen.
Replace `true` with `false` to suppress crash reporting.
If Session Replay is enabled, add `screenRecordOptedIn` as in [Session Replay Consent](#session-replay-consent), set from the user's choice in the consent screen. Without it, replay does not record.
If the user declines consent, the app can apply `UserPrivacyOptions(DataCollectionLevel.Off, false)`, which also revokes earlier consent.

### Option 2 — Root widget `initState` (testing only)

```dart
@override
void initState() {
  super.initState();
  Dynatrace().applyUserPrivacyOptions(
    UserPrivacyOptions(DataCollectionLevel.UserBehavior, true),
  );
}
```

Use the level and crash reporting value the user chose, as in Option 1. If Session Replay is enabled, add `screenRecordOptedIn: true` as in [Session Replay Consent](#session-replay-consent); without it, replay does not record.

⚠️ Option 2 silently opts in all users without consent. Use for local testing only — move to a proper consent flow before release.

## After Placing the Call

Apply the chosen placement to the relevant file. Confirm with the user which option they chose so it is reflected in the Phase 7 summary.
