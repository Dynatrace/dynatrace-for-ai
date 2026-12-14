# Build errors

An error not listed here is not yet catalogued: report the tool's message as it is and do not guess a cause.

| Symptom | Cause | Check | Fix |
|---|---|---|---|
| `Unable to locate extension.yaml in sub-directories of extension` | The command was pointed at the `extension/` folder | The argument ends in `extension` | Pass the project root, the directory that holds `extension/` |
| `FileNotFoundError` for a path under `dist` after `assemble -o dist/...` | The output directory does not exist | `dist/` is missing | Create the directory, or omit `-o` |
| `bundle.py: ... has no extension.yaml; is it an extension bundle?` | The file passed to `report` is not a built extension | Open the zip listing: it should hold `extension.zip` and a signature | Pass the signed bundle from `<stage-dir>/dist/` |
| `bundle.py: bundle name ... does not start with custom:` | The bundle was built from the project, not the staged copy | The build directory is the project root | Run `stage`, build in the stage directory |
| A passphrase prompt that never finishes | The key is encrypted and the agent cannot answer | The build waits on input | Ask the user to run the build command themselves |
