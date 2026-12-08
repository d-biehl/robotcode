# Design

## Context

See proposal.md for the motivation.

Today the Test Explorer (`testcontrollermanager.ts`) knows two things about which files are Robot Framework files, and neither covers Markdown suites:

- `hasRobotFileExtension` checks `LanguageClientsManager.fileExtensions`, which holds `robot` and `resource` plus the `contributes.robotCode.fileExtensions` of other extensions. A file event of a `.robot.md` file that is not yet a suite in the tree therefore leads to `fileEventAction` → `"none"`: no discovery on edit, save, creation or change. `containsRobotFile`, which decides whether a new folder holds Robot Framework files, uses the same check.
- `openDocumentsOf` passes the discovery only the documents whose language is one of `supportedLanguages` (`robotframework`). A Markdown suite stays a `markdown` document in the editor, so the discovery reads it from disk. A file that is already a suite is read again on every edit, but new tests appear only after a save.

The Markdown extensions of a folder are already known in the client: `getLanguageClientForResource` asks `robotcode discover info` with the folder's profiles before it starts the folder's language server, and builds the document selector and `markdownSelectors` (breakpoints, `CONTEXT_MARKDOWN_SUITES`) from the `markdown` entry of `documentFormats`. `markdownSelectors` is set only after `client.start()` has resolved. The Test Explorer already discovers a folder when the client reports `Running`, which happens during `start()`.

The discovery side needs nothing. `discover --read-from-stdin` replaces file contents through its `FileReader._get_file` patch, and Robot Framework's `MarkdownParser` reads through `FileReader`. Checked on 2026-12-07 with Robot Framework 7.5.1: `robotcode --format json discover --read-from-stdin all -I sample.robot.md -N Prj --suite Prj.Sample .`, with editor text that has a second test on stdin, returns both tests with the right lines. Without stdin text it returns only the saved test.

The project detection (`vscode-project-detection`) decides from the files alone, without Python. `isRobotProject` searches `**/*.{<fileExtensions>}` outside the skipped folders, `onFileCreated` starts a new detection only for a created file with one of `fileExtensions` or a created folder, and the activation event `workspaceContains:**/*.{robot,resource,robotrepl,robotscript}` activates RobotCode. A folder whose only Robot Framework files are `.robot.md` files is therefore no project and does not activate RobotCode, unless a `robot.toml`, `pyproject.toml` or `requirements.txt` makes it one.

The Robot Framework version is known only after a folder is taken up: the check script `bundled/tool/utils/check_robot_version.py` prints `ok` (Robot Framework 5.0 or newer) and the version. A missing or too old Robot Framework leads to the environment message and the polling, and no language server starts. The language server reads Markdown suites only when `MARKDOWN_SUPPORTED` (`RF_VERSION >= (7, 5, 1)` in `robotcode.robot.document_formats`) holds.

## Goals / Non-Goals

**Goals:**

- One source for the Markdown extensions of a folder, shared by the language server's selector, breakpoints and the Test Explorer. Only the project detection, which decides without Python, uses Robot Framework's default Markdown extension instead (D6).
- The Test Explorer's existing rules (`fileEventAction`, single-file read, debounce, folder discovery) apply to Markdown suites unchanged.

**Non-Goals:**

- The `rest` (`.robot.rst`) and `json` (`.rbt`) formats. The language server does not serve them, and the Test Explorer and the project detection keep treating them as today.
- Taking up a folder when a `.robot.md` document from a skipped folder is opened, as a `.robot` document does. A Markdown document is opened as `markdown`, and the detection already covers the `.robot.md` files outside the skipped folders.
- PyCharm, which does not support Markdown suites.
- Untitled Markdown documents. The discovery only finds files on disk.

## Decisions

### D1: The Markdown extensions come from the folder's `discover info`, through `LanguageClientsManager`

The Test Explorer asks `LanguageClientsManager` whether a path has one of its folder's Markdown extensions. These are the extensions of the `markdown` entry in the `documentFormats` that the manager already asks for. This is the same answer that decides whether the language server serves the file, so `extensions = "robot"` switches off both, and `extensions = "robot:md"` switches on both for `.md` files.

Alternatives considered:

- Add `robot.md` to `fileExtensions`. This is wrong when `extensions` replaces Robot Framework's defaults, and it misses `md`. `fileExtensions` also drives project detection, the activation events and the profile picker, which are out of scope.
- Ask the language server whether it serves a file. There is no answer for closed files that the file watcher reports, and it adds a request per event.
- Call `discover info` again in the Test Explorer. That is a second Python call per folder start with the same answer.

### D2: The extensions are recorded when `discover info` answers, before the language server starts

The first discovery of a folder runs when the client reports `Running`, which happens before `start()` resolves. If the extensions were recorded only after `start()`, as `markdownSelectors` is today, that discovery would not pass the editor text of open Markdown suites. The extensions are therefore recorded per folder right after `getDocumentFormats`. They are removed when the client does not start and when the clients stop (`stopAllClients`). A change of `robot.toml` restarts the client, which asks `discover info` again. `markdownSelectors` stays where it is, so breakpoints and the context key behave as before.

### D3: One matching rule for file events, folder scans and open documents

A path matches when its file name, compared case-insensitively, ends with `.<extension>` for one of the folder's Markdown extensions. This is the rule `hasRobotFileExtension` already applies to `fileExtensions`. It is the same for `onFileEvent` (`isRobotFile`), `containsRobotFile` and `openDocumentsOf`. Matching by suffix makes `README.md` no match for `robot.md` and `shop.robot.md` a match for `md`. The rule is a pure function, tested in `vscode-client/test/` like `documentFormatSelectors`.

### D4: Open Markdown suites are passed with their editor text

`openDocumentsOf` adds the open `file` documents of the folder whose path matches by D3 to the documents of `supportedLanguages`. Both the folder discovery and the single-file read then see the unsaved text.

### D5: `parse-include` patterns are not matched in the client

`discover info` lists the extension of each `parse-include` pattern but not the pattern (`document-formats`). With `parse-include = ["docs/*.md"]` it lists `robot.md` and `md` (measured 2026-12-07). The Test Explorer then takes `README.md` for a Robot Framework file, and an edit of it starts a folder discovery that does not change the tree. The language server's selector behaves the same way. This is intended (decided 2026-12-07): a user who includes Markdown files by patterns gets all files of that extension followed, without special handling. The requirement's "other Markdown files" are the files without a listed extension.

Rejected: put the patterns into `discover info` and match them in the client like Robot Framework's `IncludedFiles`.

### D6: The project detection counts `.robot.md` files

`robotProjectKind` (after `isRobotProject`), `onFileCreated` and the `workspaceContains` activation event in `package.json` count `robot.md` next to `fileExtensions`, as a fixed extension. The detection has to decide without Python, so it cannot ask `discover info`. `robot.md` is the Markdown extension of Robot Framework's default list. A project that changes `extensions` does so in a `robot.toml`, and that file makes the folder a project anyway.

Alternatives considered:

- Add `robot.md` to `fileExtensions`. The Test Explorer would then take `.robot.md` files for Robot Framework files also when `extensions` leaves them out, against D1.
- Count `md` as well. Every folder with a `README.md` would become a project and start a language server.

### D7: A folder of Markdown suites is a project only with Robot Framework 7.5.1, quietly otherwise

Below 7.5.1 RobotCode reads no Markdown suite. A folder that is a project only through its `.robot.md` files therefore counts as one only when its Robot Framework reads Markdown suites. Otherwise it stays as it was before this change, without a message.

- The detection tells this kind of folder apart: no configuration file makes it a project, and no file of `fileExtensions` lies outside the skipped folders, but a `.robot.md` file does.
- The check script also prints whether its Robot Framework reads Markdown suites, from `MARKDOWN_SUPPORTED`, the gate the language server uses. The client compares no version strings.
- The detection of such a folder checks its environment before it decides. When the check finds no Robot Framework that reads Markdown suites, or any other problem, the folder counts as no project and is not taken up: no environment message, no polling, no language server, no tests. Taking it up would also bring the update notification. An environment event detects such a folder again, and a restart of its language server, as after a change of its environment, detects a folder of this kind again instead of starting it. Because it is no project, the existing detection also runs again when a Robot Framework file or a configuration file appears, and such a file makes it an ordinary project.

A folder that is a project for another reason keeps the minimum 5.0, also when its only suites are `.robot.md` files.

Rejected (2026-12-08): report a Robot Framework older than 7.5.1 with the environment message, as below 5.0. When the selected Robot Framework does not read the files, the folder is simply no project.

## Risks / Trade-offs

- [Edits in the prose of a Markdown suite read the file again] → Same as comments in a `.robot` file. The read waits for the refresh queue's debounce (1 s) and keeps the tree as it is.
- [With `md` in `extensions`, every edit of a Markdown file without tests runs a folder discovery] → Robot Framework parses all of them as suites in that configuration, so this is the same as for a `.robot` file without tests. The refresh queue debounces it.
- [During a restart of the language server, file events of Markdown suites are not recognized] → The restart discovers the folder again when the new client runs, which picks up those changes.
