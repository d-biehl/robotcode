# Proposal

## Why

In VS Code, tests written in a `robotframework` code block of a Markdown suite such as `tests/shop.robot.md` do not reach the Test Explorer: the tree and the run buttons in the editor appear only after **Refresh Tests** or a restart of the language server. For `.robot` files the tree follows every edit. The `markdown-suites` change left this out on purpose, and the Markdown suites page lists it as a limit. Writing tests in Markdown suites is the point of that feature, so the tree should follow these files too.

## What Changes

- The Test Explorer in VS Code treats the files of the Markdown extensions that `robotcode discover info` lists for a workspace folder like Robot Framework files. Creating, editing, saving, changing or deleting one, and a new folder that holds such files, updates the tree without a manual refresh.
- When the Test Explorer reads tests, it passes the editor text of open Markdown suites, as it does for `.robot` files. New tests therefore appear while the user types, before the file is saved, with their run buttons in the editor.
- Markdown files outside that list, such as `README.md` with the default extensions, still start no discovery.
- A workspace folder whose only Robot Framework files are Markdown suites (`*.robot.md`) is detected as a Robot Framework project, like a folder with `.robot` files, and activates RobotCode. Today such a folder gets no language server and no Test Explorer unless it has a `robot.toml`, `pyproject.toml` or `requirements.txt` that makes it a project.
- Such a folder counts as a project only while its Robot Framework reads Markdown suites, from 7.5.1 on. With an older or no Robot Framework it stays as before this change, without a message. RobotCode checks it again when its Python environment changes or the language servers restart.
- The Markdown suites page no longer lists the missing refresh as a limit.

The discovery itself needs no change: `robotcode discover --read-from-stdin` already reads Markdown suites from the passed editor text.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vscode-test-explorer`: new requirement that Markdown suites are followed in the editor and on disk like Robot Framework files, and that other Markdown files start no discovery.
- `vscode-project-detection`: new requirements that a `.robot.md` file makes a folder a Robot Framework project and activates RobotCode, like a `.robot` file, and that a folder that is a project only through such files counts as one only with Robot Framework 7.5.1 or newer, quietly otherwise.

## Impact

- VS Code extension: `vscode-client/extension/testcontrollermanager.ts` (file events, open documents passed to the discovery, folders with suite files), `vscode-client/extension/languageclientsmanger.ts` (the Markdown extensions of each folder from `discover info`, available to the Test Explorer; `robotProjectKind` and `onFileCreated` for the project detection), `package.json` (the `workspaceContains` activation event); for the 7.5.1 condition `bundled/tool/utils/check_robot_version.py` and `vscode-client/extension/pythonmanger.ts` (whether Robot Framework reads Markdown suites) and the environment check in `languageclientsmanger.ts`.
- Tests: `vscode-client/test/`.
- Docs: `docs/src/content/docs/guides/robot-toml/markdown-suites.md`, `docs/src/content/docs/guides/vscode/test-explorer.mdx`, `docs/src/content/docs/guides/vscode/configuration.mdx`.
- No change to the Python packages, the CLI or the PyCharm plugin. PyCharm does not support Markdown suites.
