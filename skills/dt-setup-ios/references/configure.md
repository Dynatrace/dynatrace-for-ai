# Configure (iOS)

## Setup prompt

When the user copies the setup prompt from the Experience Vitals wizard, their
message contains a fenced block labeled `dynatrace-mobile-sdk-setup-config`. Example:

````text
```dynatrace-mobile-sdk-setup-config
DTApplicationID: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
DTBeaconURL: "https://example.dynatrace.com/mbeacon"
DTSessionReplayEnabled: true
DTSessionReplayForCrashesEnabled: false
DTUserInteractionsEnabled: true
DTUserOptInMode: true
```
````

Map each key:

| Prompt key | Used for |
|---|---|
| `DTApplicationID` | `DTXApplicationID` in `Dynatrace.plist` |
| `DTBeaconURL` | `DTXBeaconURL` in `Dynatrace.plist` |
| `DTSessionReplayEnabled` | Product: `true` → `DynatraceSessionReplay` |
| `DTSessionReplayForCrashesEnabled` | No extra app change. Needs `DTSessionReplayEnabled: true`. |
| `DTUserInteractionsEnabled` | No app change. User interactions are turned on or off in the frontend settings in Experience Vitals. |
| `DTUserOptInMode` | `DTXUserOptIn` in `Dynatrace.plist`, and whether Phase 4: Privacy opt-in runs |

The product is `DynatraceSessionReplay` if `DTSessionReplayEnabled` is `true`, otherwise `Dynatrace`.
Do not ask for any value the block provides.

### Missing values

If `DTApplicationID` or `DTBeaconURL` is absent or empty, ask for it, see [Collect application identification keys](#collect-application-identification-keys).

A key looks off when:

- `DTApplicationID` is not a UUID (8-4-4-4-12 hexadecimal characters, like `aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee`), for example the wizard placeholder `ApplicationID`
- `DTBeaconURL` doesn't have the form `https://your-environment.dynatrace.com/mbeacon`: `https`, a host, and a path ending in `/mbeacon`, for example the wizard placeholder `BeaconURL`

Tell the user which key looks off, without showing its value, and ask for it the same way as for a missing key.

A toggle looks off when it is empty or not `true` or `false`. Tell the user which toggle looks off.

If `DTSessionReplayEnabled` or `DTUserOptInMode` is absent or looks off, ask for it with the Phase 2: Recommend questions. Never guess a value and never fill in a default.

If `DTSessionReplayForCrashesEnabled` is `true` while `DTSessionReplayEnabled` is `false`, tell the user that Session Replay for crashes has no effect while Session Replay is off. The product still follows `DTSessionReplayEnabled`.

### Session Replay needs user opt-in mode

If Session Replay is on and user opt-in mode is off, from the setup prompt or the user's answers, explain that Session Replay is not available when user opt-in mode is off. Ask whether to turn user opt-in mode on or drop Session Replay, and continue only after the answer. Never change either value silently.

### Application ID and beacon URL

Write `DTApplicationID` and `DTBeaconURL` only into `Dynatrace.plist`. Never pass them as script arguments and never write them to a log.

## Collect application identification keys

Take `DTXApplicationID` and `DTXBeaconURL` from the `dynatrace-mobile-sdk-setup-config` block (see
[Setup prompt](#setup-prompt)) or from the user's message.

If they are missing or look off (see [Missing values](#missing-values)), ask for only those keys in Phase 2: Recommend, in the same message as the other open questions. Never guess a value. Point to the official setup documentation for where to find them: https://docs.dynatrace.com/docs/observe/digital-experience/new-rum-experience/mobile-frontends/ios/id-01-initial-setup

## Add OneAgent to the project (SPM dependency)

Use the product chosen in Phase 2: Recommend (`Dynatrace` or `DynatraceSessionReplay`).

**SPM package URL:** `https://github.com/Dynatrace/swift-mobile-sdk.git`, **Up to Next Major Version** from `8.0.0`

Add the package to the app target through the Xcode MCP server. Without a tool for it, give the user these steps:

1. Open the project in Xcode
1. **File > Add Package Dependencies...**
1. Enter URL: `https://github.com/Dynatrace/swift-mobile-sdk.git`
1. **Up to Next Major Version** from `8.0.0`
1. Add the chosen library to the app target
1. Click **Add Package**

## Create Dynatrace.plist configuration

Create `Dynatrace.plist` in the app's main source folder through the Xcode MCP server, so Xcode adds it to the app target. Without a tool for it, give the user these steps:

1. In Xcode, **File > New > File from Template...**, choose **Property List** and name it `Dynatrace`.
1. Save it in the app's main source folder with the app target checked under **Targets**.
1. Right-click the file, **Open As > Source Code**, and replace its content with the content below.
1. In the File inspector, check that **Target Membership** includes the app target.

Content:

```text
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>DTXApplicationID</key>
    <string>{USER_PROVIDED_APP_ID}</string>
    <key>DTXBeaconURL</key>
    <string>{USER_PROVIDED_BEACON_URL}</string>
    <key>DTXUserOptIn</key>
    {USER_OPT_IN_VALUE}
    <key>DTXStartupLoadBalancing</key>
    <true/>
    <key>DTXStartupWithGrailEnabled</key>
    <true/>
</dict>
</plist>
```

Replace `{USER_PROVIDED_APP_ID}` and `{USER_PROVIDED_BEACON_URL}` with the values from [Collect application identification keys](#collect-application-identification-keys), also in the manual steps.
Replace `{USER_OPT_IN_VALUE}` with `<true/>` or `<false/>` based on `DTUserOptInMode` from the setup prompt. Without a setup prompt, use the user's answer from Phase 2: Recommend.

- `DTXUserOptIn` — when `true`, starts the agent with data collection OFF, requiring explicit opt-in via the privacy API (configured in Phase 4: Privacy opt-in). When `false`, data collection starts immediately without requiring opt-in, and Phase 4 is skipped.
- `DTXStartupLoadBalancing` — enables load balancing across cluster nodes on startup.
- `DTXStartupWithGrailEnabled` — enables RUM on the latest Dynatrace on the first app start before the cluster configuration is received. Once the cluster config is cached, this flag is permanently overridden.

Do NOT add extra DTX configuration keys unless the user explicitly asks for them — the defaults are optimized for a good first experience.

## Add the Dynatrace import

Add `import Dynatrace` to the app's entry point file through the Xcode MCP server. Without a tool for it, tell the user to add `import Dynatrace` below the other imports in that file.

**For SwiftUI apps:** Add to the file containing the `@main` App struct.

**For UIKit apps:** Add to `AppDelegate.swift`.
