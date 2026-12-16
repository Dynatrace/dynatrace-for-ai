# Troubleshooting

Use this file only when data is expected under the privacy settings the customer chose (see [verify.md](verify.md#what-to-expect-with-the-chosen-privacy-settings)). Never change the customer's data collection level or crash reporting value to make data appear.

## Sessions appear but Session Replay is missing

Check in order:

1. The console capability is enabled (Experience Vitals → [Your App] → Settings → Enablement and Cost Control)
2. The Grail flags are present in `dynatrace.config.yaml`
3. The config has no `sessionReplay: enabled: false`, and `dart run dynatrace_flutter_plugin` was re-run after any change
4. Opt-in mode is on: `userOptIn true` (Android) and `DTXUserOptIn` `true` (iOS) in `dynatrace.config.yaml`, and **Enable user opt-in mode** in the app's data privacy settings in the tenant. Session Replay only works in opt-in mode.
5. The privacy call uses `DataCollectionLevel.UserBehavior` (replay does not record at `Performance` or `Off`) and `screenRecordOptedIn: true`

## No data after a few minutes

Work through these checks in order:

### 1. Re-run the configuration script

```bash
dart run dynatrace_flutter_plugin
```

The script must be re-run any time `dynatrace.config.yaml` is modified.

### 2. Verify credentials

Download the authoritative config from the Dynatrace console and compare or replace your local file:

> Experience Vitals → [Your App] → Instrumentation → Cross Platform → Flutter → Download dynatrace.config.yaml

Either replace `dynatrace.config.yaml` at the project root with the downloaded file, or open both and confirm `applicationId` and `beaconUrl` match. A trailing slash or wrong environment ID in the beacon URL will silently drop all data.

### 3. Check opt-in gate (if `userOptIn: true`)

If `userOptIn: true` is set, the SDK sends no data until `applyUserPrivacyOptions(...)` is called. Confirm the call has been reached during the test session — place a breakpoint or log statement to verify.

Also check:

- **Enable user opt-in mode** is on in the app's data privacy settings in the tenant (Experience Vitals → Mobile → [Your App] → Settings → Data Privacy). Without it, the privacy call has no effect.
- Which level the call applies. If the customer chose `DataCollectionLevel.Off`, no performance or user behaviour data is the correct result, not a fault; only crash reports are sent, and only if crash reporting is opted in. Tell the user that, and do not change the level or the crash reporting value. See [verify.md](verify.md#what-to-expect-with-the-chosen-privacy-settings).
- If the app uses a consent screen, consent was accepted in the app during the test session.

### 4. Check network connectivity

Confirm the device or simulator can reach the `beaconUrl` host. Corporate proxies or emulator network restrictions can block beacon traffic.
