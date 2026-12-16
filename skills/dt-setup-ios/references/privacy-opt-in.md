# Privacy opt-in (iOS)

## Add user opt-in privacy configuration

Run this only if `DTXUserOptIn` is `true`. If `false`, skip it.

Never hardcode the privacy settings. Use the user's answers from Phase 2 (Recommend):

- **Data collection level** — `off` (no data), `performance` (user actions and performance data) or `userBehavior` (performance plus behavior data, such as geolocation)
- **Crash reporting** — opted in or not. Crash reports and ANRs are sent only if crash reporting is opted in, regardless of the data collection level.

Through the Xcode MCP server, read the app's entry point file, then add the privacy configuration code with a TODO comment so the user knows to move it to the appropriate place (e.g., a privacy settings screen). Without a tool for it, give the user the code and where to add it:

**For SwiftUI apps (`@main` App struct file):**
Add the following inside the `App` struct's `init()` method (create one if it doesn't exist):

```text
init() {
    // TODO: Move this privacy configuration to your app's privacy settings screen.
    // These settings are provided here for a quick start with capturing monitoring data.
    // In production, this should be driven by user consent (e.g., a privacy settings screen).
    let privacyConfig = Dynatrace.userPrivacyOptions()
    privacyConfig.dataCollectionLevel = {DATA_COLLECTION_LEVEL}
    privacyConfig.crashReportingOptedIn = {CRASH_REPORTING_OPTED_IN}
    Dynatrace.applyUserPrivacyOptions(privacyConfig) { (successful) in
        // callback after privacy changed
    }
}
```

Replace `{DATA_COLLECTION_LEVEL}` with `.off`, `.performance` or `.userBehavior`, and `{CRASH_REPORTING_OPTED_IN}` with `true` or `false`, from the user's answers.

**For UIKit apps (AppDelegate):**
Add the same code inside `application(_:didFinishLaunchingWithOptions:)`.
