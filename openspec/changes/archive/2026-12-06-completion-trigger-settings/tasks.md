# Tasks: completion-trigger-settings

## 1. Test first

- [x] 1.1 Add `tests/robotcode/language_server/robotframework/parts/test_completion_triggers.py` with one test per scenario of the `completion-triggers` delta spec. Write a suite with `Library    Collections`, a test case with the lines of the scenarios and a `FOR` loop, and call `robot_completion.collect` with a `CompletionContext` of kind `TRIGGER_CHARACTER` and the character `" "` or `"\t"`, or of kind `INVOKED` for <kbd>Ctrl+Space</kbd> and for a typed letter. Switch the settings by replacing `get_config` with a `CompletionConfig`, as `test_private_keywords.py` does. For the signature help scenario call `robot_signature_help.collect` with a `SignatureHelpContext` of kind `TRIGGER_CHARACTER` and `" "`. Run `hatch run test.rf75:test tests/robotcode/language_server/robotframework/parts/test_completion_triggers.py` and verify that "Indenting a step", "Indenting inside a FOR loop" and the scenarios that switch a setting fail, and record which others already pass.

## 2. Language server

- [x] 2.1 Add `suggest_on_indentation: bool = False` and `suggest_on_separator: bool = True` to `CompletionConfig` in `packages/language_server/src/robotcode/language_server/robotframework/configuration.py` (design D3).
- [x] 2.2 In `RobotCompletionProtocolPart.collect` (`packages/language_server/src/robotcode/language_server/robotframework/parts/completion.py`), return `None` for a request triggered by `" "` or `"\t"` when the text before the cursor in the line is indentation and `suggest_on_indentation` is off, or ends with a separator after content and `suggest_on_separator` is off (design D1, D2). Verify that the module from 1.1 passes with `hatch run test.rf75:test` and `hatch run test.rf50:test` on that path, and that `test_completion_*.py`, `test_private_keywords.py` and `test_signature_help.py` still pass on Robot Framework 7.5.

## 3. PyCharm

- [x] 3.1 Check in the sources of the LSP4IJ version the plugin requires that a completion request for a typed trigger character carries the trigger kind `TriggerCharacter` and the character. Record the result in design.md under Context. If it doesn't, stop and report before 3.2.
- [x] 3.2 Add "Suggest on indentation" and "Suggest on separator" to the group Completion of the Editing page, after "Hide deprecated keywords" (design D5): the project state with the defaults `false` and `true` and its delegates (`RobotCodeProjectSettingsConfigurableProvider.kt`), the rows (`RobotCodeEditingConfigurable.kt`), labels and comments (`RobotCode.properties`), and `suggestOnIndentation` and `suggestOnSeparator` in the completion part of the settings tree (`RobotCodeServerSettings.kt`). Add both keys to `src/test/resources/settings/default-settings.json` and to the default and changed-value cases of `RobotCodeServerSettingsTest.kt`. Verify with `(cd intellij-client && ./gradlew test --tests '*RobotCodeServerSettingsTest*')`.

## 4. VS Code and docs

- [x] 4.1 Add `robotcode.completion.suggestOnIndentation` (default `false`) and `robotcode.completion.suggestOnSeparator` (default `true`) to the category Editing of `package.json`, after `hideDeprecatedKeywords`, with scope `resource` and a one-sentence description each of when the list opens by itself (design D3). Regenerate the settings reference with `hatch run create-vscode-settings-docs`. In the Completion sections of `docs/src/content/docs/guides/vscode/writing-code.mdx` and `guides/pycharm/writing-code.mdx`, say that indenting doesn't open the list, that a separator after content does, and which setting changes each; in the Editing row of `guides/pycharm/configuration.mdx`, mention when the list opens by itself. Check the three pages and the two new entries of the settings reference in `npm run docs:dev`.
- [x] 4.2 In the VS Code harness with the extension and server of this change, open a suite and verify in a test case: <kbd>Tab</kbd> twice at the start of an empty line gives eight spaces and no list; typing `L` then opens the list with `Log`; `Log` followed by <kbd>Tab</kbd> opens the list with `level=` and shows the signature help of `Log`. Then switch `robotcode.completion.suggestOnIndentation` on and verify that <kbd>Tab</kbd> at the start of an empty line opens the list.

## 5. Verification

- [x] 5.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all`, and confirm that both pass. Confirm with `git status` that no file under `_regtest_outputs` changed, or explain each changed baseline.
