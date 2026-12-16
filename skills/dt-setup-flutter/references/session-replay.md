# Session Replay

Use this reference when the user has chosen to enable Session Replay (Phase 2). It needs the replay package, the Grail flags, User Opt-In mode, and the console capability. In opt-in mode it also needs a runtime consent flag, which is added in Phase 4 — see [privacy-opt-in.md](privacy-opt-in.md).

Sections 1 and 2 run in Phase 2, right after the user says yes, so the answer is final before Phase 4. If `dynatrace.config.yaml` does not exist yet, run them right after it is obtained in Phase 3. Sections 3–5 run in Phase 5.

## 1 — Check the Grail flags

Confirm `agentBehavior.startupWithGrailEnabled true` (Android) and `DTXStartupWithGrailEnabled` (iOS) are present in `dynatrace.config.yaml`.

- **Present:** continue.
- **Absent:** add both using the Grail block in [configure.md](configure.md#grail-flags--always-add-to-both-platforms) and tell the user. Do not ask for the Dynatrace generation.

## 2 — Opt-in mode is required

Session Replay only works in User Opt-In mode. Check `userOptIn` (Android) and `DTXUserOptIn` (iOS) in `dynatrace.config.yaml`, `DTUserOptInMode` from the setup prompt, or the opt-in answer the user gave.

- **`true` on both platforms:** nothing to change. Phase 4 runs.
- **`false` or absent:** tell the user, even if they already asked for Session Replay, that Session Replay requires User Opt-In mode, and that the app then collects no data until it calls `applyUserPrivacyOptions(...)` with the user's consent. Ask whether to turn opt-in mode on or to drop Session Replay, unless the user already said in their request which of the two they want. Do not change either before the user has decided.
  - **Turn opt-in mode on:** set `userOptIn true` (Android) and `<key>DTXUserOptIn</key><true/>` (iOS), using the blocks in [configure.md](configure.md#user-opt-in--always-add-to-both-platforms), so both platforms are in the same privacy mode. Tell the user to also turn on **Enable user opt-in mode** in the app's data privacy settings in the Dynatrace tenant. Phase 4 is now required.
  - **Drop Session Replay:** treat the Session Replay answer from Phase 2 as no, and stop here.

## 3 — Add the replay package

Run:

```bash
flutter pub add dynatrace_flutter_plugin_replay
```

No `registerWith` call or other Dart setup is needed. Flutter registers the plugin automatically and recording starts with `Dynatrace().start(...)`. Do not add one.

## 4 — Re-run the configuration script

Only if `dynatrace.config.yaml` changed in this procedure (for example the Grail flags or the opt-in values were added):

```bash
dart run dynatrace_flutter_plugin
```

Do not add a `sessionReplay:` section to the config. It is only an optional build-time switch (`enabled: false` disables recording without removing the package); the package alone enables Session Replay.

## 5 — Console capability

The user must also enable Session Replay in Experience Vitals → [Your App] → Settings → Enablement and Cost Control. If the config was downloaded from the console with Session Replay selected in the wizard, this is already done — confirm with the user. The SDK reads this setting remotely via `applicationId`.
