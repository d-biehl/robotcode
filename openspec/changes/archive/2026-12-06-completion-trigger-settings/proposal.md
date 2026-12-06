# Proposal: completion-trigger-settings

## Why

Indenting a line in a test or keyword opens the completion list, with `FOR` on top, and the next <kbd>Tab</kbd> inserts `FOR` instead of more spaces (#687). In VS Code, RobotCode's own <kbd>Tab</kbd> key types four spaces, and a typed space asks the language server for completions. In a body line the server offers keywords and control structures once two spaces or a tab precede the cursor, also when nothing else is on the line. In other languages indenting never opens the list. A separator after content, such as after `Log` or `Library`, is different: there Robot Framework's separator plays the role of the comma in other languages, and the list with named arguments, library names or keywords is useful.

## What Changes

- New setting `robotcode.completion.suggestOnIndentation`, off by default: typing spaces or a tab where only whitespace precedes the cursor in the line no longer opens the completion list. Switched on, it opens as before.
- New setting `robotcode.completion.suggestOnSeparator`, on by default: typing two or more spaces or a tab after the content of a line opens the completion list as today, for example with the named arguments after `Log    `. Switched off, it doesn't.
- Unchanged in both cases:
  - <kbd>Ctrl+Space</kbd> and typing a letter always open the list;
  - a single space inside a cell, as in the keyword name `Should Be Equal`, keeps the list open;
  - the other characters that open the list, such as `.`, `{` and `/`;
  - the signature help after spaces or a tab.
- PyCharm: both settings on the Editing page, in the group Completion.
- Docs: the completion sections of the VS Code and PyCharm guides, the PyCharm configuration table, and the regenerated settings reference.
- Indenting no longer opens the list by default. Users who want the old behavior switch `suggestOnIndentation` on.

## Capabilities

### New Capabilities

- `completion-triggers`: when spaces and tabs open the completion list by themselves, and the settings that decide it.

### Modified Capabilities

- `intellij-settings`: the requirement "Completion settings take effect" gets the two new settings.

## Impact

- `packages/language_server/src/robotcode/language_server/robotframework/configuration.py`: two fields in `CompletionConfig`.
- `packages/language_server/src/robotcode/language_server/robotframework/parts/completion.py`: `RobotCompletionProtocolPart.collect` returns nothing for a space or tab trigger that a setting switches off.
- `package.json`: the two settings in the category Editing.
- `intellij-client/`: the Editing page, the project settings, the settings tree sent to the server, its texts and tests.
- Docs: `guides/vscode/writing-code.mdx`, `guides/pycharm/writing-code.mdx`, `guides/pycharm/configuration.mdx`, `reference/vscode-settings.md` (generated).
- Tests: a new module for the triggers under `tests/robotcode/language_server/robotframework/parts/`. Existing completion tests ask without a trigger character and are not affected.
