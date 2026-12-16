---
name: dt-setup-ios
description: 'Set up the Dynatrace iOS SDK (OneAgent) in an iOS project using Swift Package Manager. Guides adding the SPM dependency, creating a Dynatrace.plist configuration file, adding the import statement, adding privacy opt-in code, and building the project. Use this skill when the user wants to integrate, install, add, or set up Dynatrace monitoring in their iOS app. Also use it when the user asks how to create, customize or check Dynatrace user actions in their iOS app, or how to confirm that data or the first session from their iOS app reached Dynatrace. Keywords: Dynatrace, iOS, SDK, OneAgent, setup, install, integrate, SPM, Swift Package Manager, Info.plist, DTXApplicationID, DTXBeaconURL, user actions, mobile monitoring, RUM.'
license: Apache-2.0
compatibility: Requires macOS and Xcode 26+. Uses the Xcode MCP server when available, otherwise gives the user manual Xcode steps
argument-hint: Paste the setup prompt from the Experience Vitals wizard, or provide DTXApplicationID and DTXBeaconURL
metadata:
  author: dynatrace
  version: '1.0'
---

# Dynatrace iOS SDK Setup

This skill sets up the Dynatrace iOS SDK (OneAgent) in the user's iOS project — from zero to first event. It follows the official setup flow from the [Dynatrace documentation](https://docs.dynatrace.com/docs/observe/digital-experience/new-rum-experience/mobile-frontends/ios/id-01-initial-setup).

Use this skill when:

- The user wants to add Dynatrace monitoring to their iOS app
- The user asks to integrate, install, or set up the Dynatrace iOS SDK
- The user wants to instrument their iOS app with Dynatrace
- The user pastes a setup prompt copied from the Experience Vitals wizard

## Phase 1: Detect

1. Check the project for an existing Dynatrace setup, as described in [references/detect.md](references/detect.md#check-for-an-existing-setup). If one is found, tell the user what was found and where, say that this skill only works on a fresh setup, and stop without changing any file.
2. Before asking the user anything, verify every prerequisite in [references/detect.md](references/detect.md#check-prerequisites). If any check fails, tell the user what was found and the required minimum, and stop without changing any file. Supported versions and integration methods: [references/feature-support.md](references/feature-support.md).
3. Check whether the Xcode MCP server is available, as described in [references/detect.md](references/detect.md#check-for-the-xcode-mcp-server). This only decides whether the setup runs through the server or with manual Xcode steps, and never stops the setup. If the server is missing, tell the user that the setup continues with manual Xcode steps.
4. Check for a `dynatrace-mobile-sdk-setup-config` block in the user's message. See [references/configure.md](references/configure.md#setup-prompt).
5. Check the project for other monitoring tools, as described in [references/detect.md](references/detect.md#check-for-other-monitoring-tools). Never stop because of a finding.

## Phase 2: Recommend

If the user's message contains a `dynatrace-mobile-sdk-setup-config` block, take the product from `DTSessionReplayEnabled`. See [references/configure.md](references/configure.md#setup-prompt). Otherwise, ask the user which product they want:

- **Dynatrace** — OneAgent for automatic mobile app instrumentation
- **DynatraceSessionReplay** — OneAgent + Session Replay module (replay on crash)

If the application ID or beacon URL is missing or looks off, ask for it. See [references/configure.md](references/configure.md#collect-application-identification-keys).

Use `DTUserOptInMode` from the setup prompt as `DTXUserOptIn` to decide on the privacy opt-in code (Phase 4). Without a setup prompt, ask the user whether to turn on user opt-in mode.

If user opt-in mode is on or not known yet, also ask for the data collection level (`off`, `performance` or `userBehavior`) and whether crash reporting is opted in. Ask these in the same message as any other open question, including the opt-in mode question. They only apply when user opt-in mode is on. See [references/privacy-opt-in.md](references/privacy-opt-in.md).

If Session Replay is on and user opt-in mode is off, from the setup prompt or the user's answers, explain that Session Replay needs user opt-in mode, then ask whether to turn user opt-in mode on or drop Session Replay. Never change either value silently. See [references/configure.md](references/configure.md#session-replay-needs-user-opt-in-mode).

Start Phase 3 once every open question is answered.

## Phase 3: Install

1. Take the application identification keys (`DTXApplicationID`, `DTXBeaconURL`) from the setup prompt or the user's answers in Phase 2. Write the keys only into `Dynatrace.plist`. Never pass them as script arguments and never write them to a log.
2. Add the Dynatrace Swift package with the product from Phase 2.
3. Create `Dynatrace.plist` in the app target.
4. Add `import Dynatrace` to the app's entry point file.

Run steps 2–4 and Phase 4 through the Xcode MCP server. Before you decide a tool is missing, look through all of the Xcode MCP server's tools, and search for them if your client loads tools on demand. If the Xcode MCP server is missing, give the user the manual steps for all of Phase 3 in one message. If it has no tool for a step, give the user the manual step for that step only, wait until the user says it is done, then continue through the Xcode MCP server. In the manual way, go phase by phase with the user: wait until the user says a phase is done before you start the next one. Never change the project with command-line tools or by writing files to disk.

See [references/configure.md](references/configure.md) for the details and the manual steps.

## Phase 4: Privacy opt-in

If `DTXUserOptIn` is `true`, add the user opt-in privacy configuration code to the app's entry point (SwiftUI `App` struct `init()` or UIKit `application(_:didFinishLaunchingWithOptions:)`), with the data collection level and crash reporting answers from Phase 2. If `false`, skip this phase.

See [references/privacy-opt-in.md](references/privacy-opt-in.md).

## Phase 5: Features

- Session Replay: added by choosing the `DynatraceSessionReplay` product in Phase 2. See [references/session-replay.md](references/session-replay.md).

## Phase 6: Verify

Build and run the app and check the console for a `Dynatrace OneAgent` line. Follow the steps in [references/verify.md](references/verify.md).

Run each check through the Xcode MCP server. If it has no tool for a check, give the user the manual steps from that check on. Never stop only because the Xcode MCP server or a tool is missing.

Stop at the first failed check, say which check failed and what to do, and never report the setup as done. Then give the Summary (Phase 7).

## Phase 7: Summary

Leave the app running in the simulator so the user can interact with it and generate events that will appear in their Dynatrace environment. Do NOT stop the app or shut down the simulator.

Before you give the Summary, read the app target's `PRODUCT_BUNDLE_IDENTIFIER` in `project.pbxproj`.

Give this Summary. Use it exactly: same headings, rows, order and wording. Fill only the `<…>` parts and pick one state per row. A check is ✅ passed when you ran it and it passed, ✅ confirmed by you only when the user ran it by hand. Config in app is check 3 in [verify.md](references/verify.md). Keep `<your application ID>` as written; never put the real application ID in the query. Reply with only this Summary: no text before it, no lines added inside it, nothing after the Next steps list. Use the docs links exactly as written; never build or guess a link.

Row states:

- Views / navigation: ✅ on for UIKit. ⚠️ needs setup for SwiftUI views (they need the Dynatrace SwiftUI Instrumentor).
- Web requests: ✅ on (`URLSession`).
- Crash reporting, ANR: ✅ on. With user opt-in on, ✅ only if crash reporting is opted in, else ❌ off.
- Session Replay: ✅ on with the `DynatraceSessionReplay` product, else ❌ off.
- `<app identifier>`: the app's bundle identifier.

```markdown
## Dynatrace setup summary

**Project:** <app name> (iOS)

### Features
| Feature | State |
|---|---|
| App start | ✅ on / ❌ off |
| Views / navigation | ✅ on / ⚠️ needs setup |
| Web requests | ✅ on / ❌ off / ⚠️ needs setup |
| Crash reporting | ✅ on / ❌ off |
| ANR | ✅ on / ❌ off |
| User actions (automatic) | ✅ on / ❌ off |
| User interactions | set in Dynatrace |
| Session Replay | ✅ on / ❌ off |
| Session Replay for crashes | set in Dynatrace |
| User opt-in (privacy) | ✅ on / ❌ off |

### Verification
| Check | Result |
|---|---|
| Build | ✅ passed / ❌ failed / ✅ confirmed by you / ➖ not run (<why>) |
| Config in app | ✅ passed / ❌ failed / ✅ confirmed by you / ➖ not checked |
| Agent started | ✅ passed / ❌ failed / ✅ confirmed by you / ➖ not run (<why>) |
| First session | see "Check your first session" |

### Support and limitations
- Other monitoring tools: none found / found: <tool>. Running another monitoring tool alongside Dynatrace isn't recommended.
- Full list: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/ios/id-02-support-and-limitations

### Check your first session
In the running app:
1. Tap a few buttons or controls.
2. Navigate to another screen and back.
3. Send the app to the background, then open it again. This sends the session.

Data can take a few minutes to appear. Then, in a Notebook, run (take the application ID from the frontend's instrumentation settings in Experience Vitals):

    fetch user.events
    | filter dt.rum.instrumentation.id == "<your application ID>"

If you don't have the application ID at hand, filter by the app identifier instead:

    fetch user.events
    | filter app.bundle == "<app identifier>"

Or in Experience Vitals: Overview > Mobile > select <app name>.

If nothing shows up and user opt-in is on: no data arrives until the app runs the consent call.

More about DQL: https://docs.dynatrace.com/docs/platform/grail/dynatrace-query-language/dql-guide

### Next steps
<only the lines below that apply; add no others:>
- <consent call: where to add it> Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/ios/id-04-privacy-and-data-collection
- <each "needs setup" row: the step> Docs: <https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/ios/id-05-app-performance or https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/ios/id-06-web-request-performance>
- User interactions: check it in Experience Vitals > frontend settings.
- <only when Session Replay is off: Session Replay for crashes has no effect while Session Replay is off>
- <only when detect.md gives an action for the tool found: that action>
- Ask me about manual user actions, custom events or other APIs if you need more than automatic capture. Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/ios/id-10-user-actions, https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/ios/id-03-configuration
```

### Check user actions

If the user asks how to check their user actions, give [Check user actions](references/user-actions.md#check-user-actions). Never show it otherwise.

## Phase 8: Troubleshooting

- Build fails → show the build errors and help the user resolve them.
- A verification check fails → action per failed check.

See [references/troubleshooting.md](references/troubleshooting.md).
