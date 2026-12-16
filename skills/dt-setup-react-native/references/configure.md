# Configure (React Native)

Use this reference in Phase 3.

## Obtain `dynatrace.config.js` (only if no file was found)

**Prompt mode:** write the file from the template as described in [config-js.md](config-js.md#from-the-experience-vitals-prompt). Don't offer the options below.

Without the prompt, ask the user which approach they prefer:

**Option A — Download from console (recommended):**

1. Open their Dynatrace environment
1. Navigate to: Experience Vitals → New Frontend → Mobile
1. Enter app name and choose **React Native** as the platform
1. On the **Select capability and settings** screen, configure monitoring features (crash reporting, user action monitoring, Session Replay, etc.). These settings can be changed later via Experience Vitals → [App] → Settings → Enablement and Cost Control.
1. Download `dynatrace.config.js` and place it at the project root (same level as `package.json`)

Once the file is in place, apply the `userOptIn` check from Phase 1 and flag Phase 4 if needed.

**Option B — Provide credentials manually:**
Read `references/config-js.md` for the full template and conditional blocks. Collect all required values from the user before creating any files, then apply the `userOptIn` check and flag Phase 4 if needed.

## Install the plugin

Read `package.json` first.

Run:

```bash
npm install @dynatrace/react-native-plugin
```

The plugin is required at runtime including in release builds.

Note: `npm install` alphabetically sorts the `dependencies` object in `package.json`. Existing entries may appear reordered after this step — this is expected npm behavior, not an error.

## Install iOS pods (macOS only)

If on macOS and targeting iOS, run:

```bash
cd ios && pod install && cd ..
```

Confirm success before continuing. CocoaPods must be installed (`gem install cocoapods` if missing). If the Session Replay package is added later (Phase 5), run `pod install` again.

## Register Babel plugin and JSX runtime in `babel.config.js`

### Expo only: make sure `babel-preset-expo` can be found

Newer Expo SDKs keep `babel-preset-expo` nested under `node_modules/expo/node_modules/`. Metro resolves the names in `presets` from the project root, so a `babel.config.js` that names it fails with `Cannot find module 'babel-preset-expo'` and the app never loads. Before changing `babel.config.js`, run `node -p "require.resolve('babel-preset-expo')"` in the project root. If it fails, run `npx expo install babel-preset-expo`, which adds the version that matches the Expo SDK.

### Register Babel plugin

Read `babel.config.js`. Append `BabelPluginDynatrace` to the `plugins` array, **just before** `react-native-reanimated/plugin` if that plugin is present (reanimated must always be last):

```js
module.exports = {
  presets: ['module:@react-native/babel-preset'],
  plugins: [
    // ... existing plugins ...
    '@dynatrace/react-native-plugin/instrumentation/BabelPluginDynatrace',
    // react-native-reanimated/plugin goes here if present — must stay last
  ],
};
```

Common mistakes to flag and correct:

- Placing the plugin in `presets` instead of `plugins`
- Placing `BabelPluginDynatrace` after `react-native-reanimated/plugin` — reanimated must always be the absolute last plugin

### Register JSX runtime

Read `babel.config.js` and determine which preset the project uses — this controls how the JSX runtime is registered.

#### Expo (`babel-preset-expo`)

If `babel-preset-expo` appears in `presets`, set `jsxImportSource` **on the preset itself**. Do not add a separate `@babel/plugin-transform-react-jsx` plugin — Expo's preset already owns the JSX transform, and stacking a second JSX plugin over it breaks the instrumentation.

```js
module.exports = function (api) {
  api.cache(true);
  return {
    presets: [
      ['babel-preset-expo', {
        jsxRuntime: 'automatic',
        jsxImportSource: '@dynatrace/react-native-plugin',
      }],
    ],
    plugins: [
      '@dynatrace/react-native-plugin/instrumentation/BabelPluginDynatrace',
      'react-native-reanimated/plugin',  // stays last
    ],
  };
};
```

- If a different `jsxImportSource` is already set: replace it with `'@dynatrace/react-native-plugin'`.
- Remove any existing `@babel/plugin-transform-react-jsx` plugin entry — it must not coexist with the preset-level `jsxImportSource` on `babel-preset-expo`.

#### Bare React Native (`@react-native/babel-preset` or `metro-react-native-babel-preset`)

For metro 0.72.0+ (React Native 0.71+), add `@babel/plugin-transform-react-jsx` with the Dynatrace `importSource` **before** `BabelPluginDynatrace` in the plugins array:

```js
module.exports = {
  presets: [
    ['module:@react-native/babel-preset', { unstable_transformProfile: 'hermes-stable' }],
  ],
  plugins: [
    ['@babel/plugin-transform-react-jsx', {
      runtime: 'automatic',
      importSource: '@dynatrace/react-native-plugin',
    }],
    '@dynatrace/react-native-plugin/instrumentation/BabelPluginDynatrace',
    'react-native-reanimated/plugin',  // stays last
  ],
};
```

The required plugin order is:

1. `@babel/plugin-transform-react-jsx` (JSX runtime — first)
1. `BabelPluginDynatrace` (auto-instrumentation — before reanimated)
1. `react-native-reanimated/plugin` (must be absolutely last)

- If a different `importSource` is set: replace it with `'@dynatrace/react-native-plugin'`.

After any Babel change, reset Metro cache on next build:

```bash
npx react-native start --reset-cache
```

## Run `npx instrumentDynatrace`

```bash
npx instrumentDynatrace
```

This reads `dynatrace.config.js` and automatically configures Android `build.gradle` and iOS `Info.plist`. **Must be re-run whenever `dynatrace.config.js` changes.**

Common mistakes to flag and correct:

- Skipping this step after changing `dynatrace.config.js`
- Using `react-native instrument-dynatrace` — same effect but deprecated for RN 0.70+
- Manual edits to `build.gradle` or `Info.plist` — not needed, the script handles it

If `android/` and `ios/` folders exist but automatic plist discovery fails, pass explicit paths:

```bash
npx instrumentDynatrace plist=ios/YourApp/Info.plist
```

**Expo only:** If `android/` and `ios/` folders did not exist, `npx expo prebuild` already ran in Phase 1 (step 3), before anything else was written. Run `npx instrumentDynatrace` now.

## Manual SDK startup (only if `autoStart: false`)

**Skip this step if `autoStart` is `true` or absent in `dynatrace.config.js` — the SDK starts automatically.**

Check `dynatrace.config.js` for `autoStart: false` in the `react` block. If present, the SDK will not start on its own and no data will be collected until `Dynatrace.start()` is called explicitly.

Native auto start must be disabled in the same file, and the native blocks must **not** carry `applicationId` / `beaconUrl` (on iOS, `npx instrumentDynatrace` fails if `DTXApplicationID` or `DTXBeaconURL` are present while `DTXAutoStart` is `false`):

- **Android:** replace the `autoStart { ... }` block with `autoStart.enabled false` and keep every other setting the app needs (`userOptIn`, `sessionReplay.enabled true`, `agentBehavior.*`) — the Gradle plugin still applies them at build time.
- **iOS:** the plugin's guidance is that `DTXAutoStart` = `false` is the only property for a manual startup; other iOS keys are not guaranteed to be used. Pass anything else (for example opt-in mode) at runtime through `ConfigurationBuilder`.

```js
module.exports = {
  react: {
    autoStart: false,
    // ...
  },
  android: {
    config: `
      dynatrace {
        configurations {
          defaultConfig {
            autoStart.enabled false
            agentBehavior.startupLoadBalancing true
            agentBehavior.startupWithGrailEnabled true
            // keep userOptIn / sessionReplay.enabled here if they were set
          }
        }
      }
    `,
  },
  ios: {
    config: `
      <key>DTXAutoStart</key>
      <false/>
    `,
  },
};
```

Re-run `npx instrumentDynatrace` after changing these blocks.

Add the startup call at the top level of the app entry file (for example `App.tsx` or `index.js`). Any logic that depends on the SDK being ready goes after the `await`:

```ts
import { Dynatrace, ConfigurationBuilder } from '@dynatrace/react-native-plugin';

await Dynatrace.start(
  new ConfigurationBuilder('<BEACON_URL>', '<APPLICATION_ID>').buildConfiguration()
);
// SDK is initialized — place any SDK-dependent logic here
```

Replace `<BEACON_URL>` and `<APPLICATION_ID>` with the values for the target app (from the console's `dynatrace.config.js` download or the user's credentials).

**Important:** With manual startup, `beaconUrl` and `applicationId` come only from the `ConfigurationBuilder` call. If native auto start is *not* disabled as shown above, the runtime values are discarded and the config-file values are used. Other `react` options in `dynatrace.config.js` (for example `lifecycle`) remain the baseline for manual startup.

**Opt-in mode with manual startup:** `ConfigurationBuilder` has its own `userOptIn` setting that is passed to the native agent on `start` and defaults to `false`. If User Opt-In mode is on (Phase 1, or switched on for Session Replay in Phase 2), add `.withUserOptIn(true)` before `.buildConfiguration()` so the runtime value matches the config, and still make the `applyUserPrivacyOptions(...)` call in Phase 4.

**Tradeoff:** Manual startup causes the SDK to miss the native application start event and any interactions that happen before `start()` is called. Use `autoStart: true` (the default) unless runtime credential injection is a hard requirement.
