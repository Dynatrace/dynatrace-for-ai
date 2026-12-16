# Verify (iOS)

Run the checks in this order. Stop at the first check that fails, tell the user which check failed and what to do (see [troubleshooting.md](troubleshooting.md#verification-fails)), and never report the setup as done.

Run each check through the Xcode MCP server. Before you decide a tool is missing, look through all of the Xcode MCP server's tools, and search for them if your client loads tools on demand.

If the Xcode MCP server is missing, or has no tool for a check, never stop there. Give the user the manual step for that check and every step after it in one message, each one depending on the one before. Ask the user to tell you which step fails.

## 1. Find the project in Xcode

Find the Xcode window that has the user's project open, and use it for every Xcode call below. If the project is not open in Xcode, ask the user to open it.

Manually: the user opens the project in Xcode.

## 2. Build

Build the project through the Xcode MCP server. If the build fails, show the build errors and help the user resolve them.

Manually: the user builds with Cmd+B and shares any build errors.

## 3. Check Dynatrace.plist

Read `Dynatrace.plist` through the Xcode MCP server and check that:

- `DTXApplicationID` and `DTXBeaconURL` are set and not empty
- `DTXUserOptIn` matches the value chosen in Phase 2

Reading it from disk doesn't count. A file Xcode can't find is not in the app target, so it is not bundled and the agent starts without its configuration. Then this check fails.

Manually: the user selects `Dynatrace.plist` in Xcode and confirms that the app target is ticked under **Target Membership** in the File inspector, both keys have a value, and `DTXUserOptIn` has the value chosen in Phase 2. Ask for yes or no, never for the values.

Never show the `DTXApplicationID` or `DTXBeaconURL` values.

## 4. Pick a simulator

Through the Xcode MCP server, keep the active run destination if it is a simulator that Xcode marks as eligible. Otherwise switch to an eligible simulator. Xcode marks simulators below the deployment target as not eligible. If no eligible simulator exists, tell the user to install a simulator runtime that matches the deployment target and stop.

Manually: the user picks a simulator in the Xcode toolbar that runs the deployment target or later.

## 5. Launch the app

Run the app through the Xcode MCP server and wait until it returns. It boots the simulator, installs and launches the app. Leave the app running.

Manually: the user runs the app with Cmd+R and leaves it running.

## 6. Check the agent started

Search the app's console output in Xcode for `Dynatrace OneAgent`. At least one line must show up. It shows the agent started with its configuration.

Manually: the user types `Dynatrace OneAgent` in the Xcode console filter and confirms that a line shows up.

## 7. First session

The skill cannot check the tenant itself. The steps to send and confirm the first session are in the Summary, under "Check your first session" (see Phase 7 in [SKILL.md](../SKILL.md#phase-7-summary)).
