# Troubleshooting (iOS)

## Build fails

If the build fails, show the build errors and help the user resolve them.

## Verification fails

Tell the user which check failed and what to do. Never report the setup as done.

| Failed check                                  | What to do                                                                                     |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Project not open in Xcode                     | Ask the user to open the project in Xcode, then run the verification again                     |
| Build                                         | Show the build errors and help the user resolve them                                           |
| `Dynatrace.plist` not found in the project    | Move `Dynatrace.plist` into the app target folder, then run the verification again             |
| `Dynatrace.plist` key empty or opt-in differs | Fix the value in `Dynatrace.plist` with the value from Phase 2 or Phase 3                      |
| No eligible simulator                         | Install a simulator runtime that matches the deployment target                                 |
| App launch                                    | Show the launch error; build again, then launch again                                          |
| No `Dynatrace OneAgent` line in the console   | Check that `import Dynatrace` is in the entry point file, the package is linked to the app target, and `Dynatrace.plist` is in the app target |
