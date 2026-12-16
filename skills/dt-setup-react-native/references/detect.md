# Detect (React Native)

Use this reference in Phase 1.

## Contents

- [Check the project location](#check-the-project-location)
- [Check for an existing setup](#check-for-an-existing-setup)
- [Check for the Experience Vitals prompt config](#check-for-the-experience-vitals-prompt-config)
- [Check for `dynatrace.config.js`](#check-for-dynatraceconfigjs)
- [Check for other monitoring tools](#check-for-other-monitoring-tools)

Work through the steps below in order, interacting with the user at each decision point. Read actual project files before suggesting changes — do not assume the current state.

## Check the project location

Find the project root before anything else. It is the directory whose `package.json` depends on `react-native` or `expo`. Also check whether the repository is a monorepo: look for `workspaces` in the root `package.json`, `pnpm-workspace.yaml`, `lerna.json`, `nx.json`, `turbo.json`, or more than one `package.json` outside `node_modules` that depends on `react-native`.

```bash
find . -name package.json -not -path '*/node_modules/*' -exec grep -lE '"(react-native|expo)"' {} +
ls pnpm-workspace.yaml lerna.json nx.json turbo.json 2>/dev/null
grep -l '"workspaces"' package.json 2>/dev/null
find . -name dynatrace.config.js -not -path '*/node_modules/*'
```

- **One candidate:** it is the project root. Run every later check and step inside it.
- **Several candidates (monorepo):** list them and ask the user which app to set up. Use that directory as the project root and search only inside it.
- **None:** tell the user this is not a React Native or Expo project and stop.
- **`dynatrace.config.js` found outside the project root:** tell the user where it was found and that it must lie at the project root, next to `package.json`. Do not use it. Ask the user to move it or to confirm which app is meant.

## Check for an existing setup

This skill only works on a fresh setup. Before anything else, search the project root for these signs of an earlier Dynatrace setup:

| Sign | Where to look |
|---|---|
| Dynatrace packages | `package.json` lists `@dynatrace/react-native-plugin` or `@dynatrace/react-native-session-replay`, under any dependency section |
| Babel plugin | `babel.config.js` contains `BabelPluginDynatrace` |
| Legacy Metro transformer | `metro.config.js` contains `dynatrace-transformer` |
| Android Gradle config | `android/build.gradle` or `android/app/build.gradle` contains a `dynatrace {` block or `com.dynatrace` |
| iOS keys | Any `Info.plist` under `ios/` with a `DTX` key (for example `DTXApplicationID`, `DTXBeaconURL`) |
| Imports | Any `.js`, `.jsx`, `.ts` or `.tsx` file outside `node_modules` imports `@dynatrace/react-native-plugin` or `@dynatrace/react-native-session-replay` |

```bash
grep -lE '@dynatrace/react-native-(plugin|session-replay)' package.json
grep -l 'BabelPluginDynatrace' babel.config.js
grep -l 'dynatrace-transformer' metro.config.js
grep -lE 'dynatrace[[:space:]]*\{|com\.dynatrace' android/build.gradle android/app/build.gradle
grep -rl '<key>DTX' --include=Info.plist ios
grep -rlE '@dynatrace/react-native-(plugin|session-replay)' --include='*.js' --include='*.jsx' --include='*.ts' --include='*.tsx' --exclude-dir=node_modules --exclude-dir=android --exclude-dir=ios .
```

A `dynatrace.config.js` alone is not a sign of an existing setup. It is input: the user downloaded it from the console or provides it. The checks below read it.

A `grep` that reports an error because the file does not exist (for example no `metro.config.js`) means the sign is not present. Only a match counts as a sign.

If none of the signs is found, continue.

If any is found:

- Tell the user which signs were found and in which files.
- Do not show the values of `applicationId` or `beaconUrl`.
- Say that this skill only works on a fresh setup and does not repair or change an existing one.
- Stop. Do not change any file.

## Check for the Experience Vitals prompt config

Look in the user's message for a fenced block tagged `dynatrace-mobile-sdk-setup-config`. The Experience Vitals setup page generates it:

````text
```dynatrace-mobile-sdk-setup-config
DTApplicationID: "<APPLICATION_ID>"
DTBeaconURL: "<BEACON_URL>"
DTSessionReplayEnabled: true/false
DTSessionReplayForCrashesEnabled: true/false
DTUserInteractionsEnabled: true/false
DTUserOptInMode: true/false
```
````

- **Block present:** prompt mode. Validate every key before using it:
  - `DTApplicationID`: UUID, `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`
  - `DTBeaconURL`: `https://` URL ending in `/mbeacon`, with no whitespace, quotes, backticks, `<`, `>` or `$`
  - The four toggles: `true` or `false`
- **A key is missing or invalid:** ask the user for that key only. Never guess or fill in a default.
- **Block absent:** no prompt mode. Continue with the steps below and the questions in the other phases.

In prompt mode, the values from the block replace the questions about User Opt-In mode, Session Replay and the config download.

## Check for `dynatrace.config.js`

Before asking the user anything, check whether `dynatrace.config.js` exists at the project root. It is input for this setup, not an existing setup (see above).

- **File exists:** Read it, show the `applicationId` and `beaconUrl`, and confirm they match the target environment. If the user already confirmed them in their message, do not show the values and do not ask again (with manual startup, `autoStart: false`, they are intentionally absent — see the manual startup section in `references/configure.md`). If correct, run the `userOptIn` check below and skip obtaining the config in Phase 3 (config is already present); still do Phase 2. A config downloaded from the console ships with `react.debug: true` and `DTXLogLevel` `ALL` — mention that debug logging should be removed before a production build.
- **File does not exist:** Obtain it in Phase 3.
- **File exists and prompt mode:** compare the file with the prompt values. Name the keys that differ and ask whether to overwrite the file with the prompt values. Never overwrite it silently.

**`userOptIn` check:**

In prompt mode, `DTUserOptInMode` is the value. Don't ask the question below. If it is `true`, flag Phase 4.

Inspect the file for `userOptIn` (Android block) and `DTXUserOptIn` (iOS block).

- **Present on both platforms:** Trust the value as-is. If `true`, flag Phase 4. If `false`, skip Phase 4 unless the user chooses Session Replay in Phase 2, which requires switching opt-in on.
- **Absent from either platform:** Ask the user: **"Do you have User Opt-In mode enabled or disabled?"** (If unsure: Experience Vitals → Mobile → [Your App] → Settings → Data Privacy.) Add the missing value to the relevant platform(s), then flag Phase 4 if the final value is `true`.

## Check for other monitoring tools

Look in `package.json` for other crash reporting, performance or analytics SDKs, for example Firebase (Crashlytics, Performance Monitoring, Analytics), Sentry, Bugsnag, Datadog, New Relic, AppDynamics, Instabug or Embrace.

```bash
grep -oiE '"(@react-native-firebase/(crashlytics|perf|analytics)|@sentry/react-native|@bugsnag/[a-z-]+|@datadog/mobile-react-native[a-z-]*|newrelic-react-native-agent|@appdynamics/[a-z-]+|instabug-reactnative|@embrace-io/[a-z-]+)"' package.json | sort -u
```

Never stop because of a finding. Name each tool found in the Summary.
