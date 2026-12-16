# Configure `dynatrace.config.yaml`

Use this reference in Phase 3 when Phase 1 found no `dynatrace.config.yaml` at the project root. With a [setup prompt](#setup-prompt), write the file from the [base config](#base-config-always-include) plus the Grail flags and user opt-in blocks, with the prompt values, and never offer Option A or B. Without one, ask the user which approach they prefer: Option A (download from console) or Option B (provide credentials manually). The [`userOptIn` check](#useroptin-check) runs on every config file, also on one found in Phase 1.

## Setup prompt

The Experience Vitals setup page gives the user a prompt with this block:

````text
```dynatrace-mobile-sdk-setup-config
DTApplicationID: "ApplicationID"
DTBeaconURL: "BeaconURL"
DTSessionReplayEnabled: true
DTSessionReplayForCrashesEnabled: false
DTUserInteractionsEnabled: true
DTUserOptInMode: true
```
````

| Key | Use |
| --- | --- |
| `DTApplicationID` | Android `applicationId`, iOS `DTXApplicationID` |
| `DTBeaconURL` | Android `beaconUrl`, iOS `DTXBeaconURL` |
| `DTUserOptInMode` | Android `userOptIn`, iOS `DTXUserOptIn` |
| `DTSessionReplayEnabled` | The Session Replay answer for Phase 2. No config key. |
| `DTSessionReplayForCrashesEnabled` | No app change. Needs `DTSessionReplayEnabled: true`. |
| `DTUserInteractionsEnabled` | No app change. User interactions are turned on or off in the frontend settings in Experience Vitals. |

Do not ask for any value the block provides. Never pass the application ID or beacon URL as script arguments and never write them to a log.

### Missing values

If `DTApplicationID` or `DTBeaconURL` is absent or looks off, tell the user which key it is, without showing its value, and ask for it with the Phase 2 questions. Never guess a value.

- `DTApplicationID` looks off unless it is a UUID: `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`, hexadecimal.
- `DTBeaconURL` looks off unless it is `https`, has a host, and its path ends with `/mbeacon`.
- A toggle looks off when it is empty or not `true` or `false`. If `DTSessionReplayEnabled` or `DTUserOptInMode` is absent or looks off, ask for it with the Phase 2 questions. Never fill in a default.

If `DTSessionReplayForCrashesEnabled` is `true` while `DTSessionReplayEnabled` is `false`, tell the user that Session Replay for crashes has no effect while Session Replay is off.

## Option A — Download from console (recommended)

1. Open their Dynatrace environment
1. Navigate to: Experience Vitals → New Frontend → Mobile
1. Enter app name and choose **Flutter** as the platform
1. On the **Select capability and settings** screen, configure monitoring features (Crash reporting, user action monitoring, Session Replay, etc.). These settings can be changed later via Experience Vitals → [App] → Settings → Enablement and Cost Control.
1. Download `dynatrace.config.yaml` and place it at the project root (same level as `pubspec.yaml`)

Once the file is in place, apply the [`userOptIn` check](#useroptin-check) and flag Phase 4 if needed.

## Option B — Provide credentials manually

Use this when the user cannot download `dynatrace.config.yaml` from the Dynatrace console and needs to create it manually. Collect all required values from the user before creating any files, then apply the [`userOptIn` check](#useroptin-check) and flag Phase 4 if needed.

### Required information

Collect all of the following before writing the file:

1. `applicationId` — format: `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`
2. `beaconUrl` — format: `https://<environment-id>.live.dynatrace.com/mbeacon` (or a cluster-specific URL)
3. User Opt-In mode: check Experience Vitals → Mobile → [Your App] → Settings → Data Privacy

### Base config (always include)

```yaml
android:
  config:
    "dynatrace {
      configurations {
        defaultConfig {
          autoStart{
            applicationId '<APPLICATION_ID>'
            beaconUrl '<BEACON_URL>'
          }
          agentBehavior.startupLoadBalancing true
        }
      }
    }"

ios:
  config:
    "<key>DTXApplicationID</key>
    <string><APPLICATION_ID></string>
    <key>DTXBeaconURL</key>
    <string><BEACON_URL></string>
    <key>DTXStartupLoadBalancing</key>
    <true/>
    "
```

### Grail flags — always add to both platforms

Android — inside `defaultConfig`, after `agentBehavior.startupLoadBalancing true`:

```text
agentBehavior.startupWithGrailEnabled true
```

iOS — after `DTXStartupLoadBalancing`:

```text
<key>DTXStartupWithGrailEnabled</key>
<true/>
```

### User Opt-In — always add to both platforms

Android — inside `defaultConfig`, after the Grail line:

```text
userOptIn true
```

or

```text
userOptIn false
```

iOS — after `DTXStartupWithGrailEnabled`:

```text
<key>DTXUserOptIn</key><true/>
```

or

```text
<key>DTXUserOptIn</key><false/>
```

### After writing the file

- If `userOptIn` is `true`: the privacy options call (Phase 4) is required — flag it.
- If `userOptIn` is `false`: Phase 4 can be skipped.

## `userOptIn` check

With a setup prompt, `DTUserOptInMode` is the value. Do not ask the question below. If it is `true`, flag Phase 4.

Without one, inspect the file for `userOptIn` (Android) and `DTXUserOptIn` (iOS).

- **Present on both platforms:** Trust the value as-is. If `true`, flag Phase 4 (privacy opt-in). If `false`, skip Phase 4.
- **Absent from either platform:** Ask the user: **"Do you have User Opt-In mode enabled or disabled?"** (If unsure: Experience Vitals → Mobile → [Your App] → Settings → Data Privacy.) Add the missing value to the relevant platform(s), then flag Phase 4 if the final value is `true`.
