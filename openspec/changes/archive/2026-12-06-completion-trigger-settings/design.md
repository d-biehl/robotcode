# Design: completion-trigger-settings

## Context

See proposal.md for the problem. Verified facts:

- **RobotCode's <kbd>Tab</kbd> in VS Code.** `package.json` binds <kbd>Tab</kbd> in Robot Framework files to the command `type` with four spaces while `robotcode.editor.4SpacesTab` is on (the default). The `when` clause excludes `suggestWidgetVisible`, so once the list is open, <kbd>Tab</kbd> falls back to VS Code's "accept suggestion". `type` counts as typing, so the last space is a trigger character.
- **Trigger characters of the server.** Completion: `" "`, `"*"`, `"\t"`, `"."`, `"/"`, `"{"`, `"="` and `os.sep` (`RobotCompletionProtocolPart.collect`). Signature help: `" "` and `"\t"`, also as retrigger characters. `collect` gets the `CompletionContext` with `trigger_kind` and `trigger_character`, but no completion code looks at them today.
- **What a space trigger offers today** (RF 7.5, measured with `robot_completion.collect` and `TRIGGER_CHARACTER " "`):

  | Text before the cursor | Offered |
  |---|---|
  | `    ` in a test, `        ` in a `FOR` loop | 191 items, `FOR`, `IF`, `TRY`, … first |
  | `    Log    ` | `message=`, `level=`, `html=`, … |
  | `    ${x}=    ` | keywords |
  | `Library    ` | library and module names |
  | `    Should Be ` (one space) | the keyword list, needed to type keyword names with spaces |

- **Other languages.** VS Code's TypeScript extension has `" "` as a completion trigger character, but completes after a space only when the line up to the cursor is `import`. Pyright has no space trigger (`.`, `[`, quotes); both open the signature help, not the completion list, on `,`.
- **VS Code defaults for Robot Framework files** (`configurationDefaults`): `editor.wordBasedSuggestions` is `off`, `editor.quickSuggestions` is `{"strings": "on"}`. Typing a letter is expected to ask for completion through the quick suggestions; task 4.2 checks it in VS Code.
- **Settings.** The completion settings are in the category Editing of `package.json`, scope `resource`, read through `CompletionConfig` (`configuration.py`, section `robotcode.completion`). PyCharm has them on the Editing page in the group Completion, stored per project (`RobotCodeProjectSettingsConfigurableProvider.kt`), sent in the settings tree (`RobotCodeServerSettings.kt`), with the defaults pinned in `src/test/resources/settings/default-settings.json`.
- **Existing tests** call `robot_completion.collect` with no context or with `INVOKED`, so the new rule doesn't change them.
- **LSP4IJ 0.30.1** (the version the plugin requires, checked in its sources for task 3.1): an auto popup opened by a trigger character of the server sends `TriggerCharacter` with that character (`LSPCompletionSupport.createCompletionContext`), every other request `Invoked`. When a trigger character gets no items, `LSPCompletionContributor` restarts the completion on the next change of the prefix, so a letter typed after the indentation asks the server again.

## Goals / Non-Goals

**Goals:**
- Typed whitespace opens the list by itself only where the settings allow it; asking for completion explicitly or by typing a letter always works.

**Non-Goals:**
- The pipe-separated format (`| Log | msg |`).
- Changing VS Code's or PyCharm's keys, or RobotCode's <kbd>Tab</kbd> binding.
- Which items the list offers.

## Decisions

### D1: The server decides from the request, the trigger characters stay

`RobotCompletionProtocolPart.collect` returns `None` before it builds anything when the request was triggered by `" "` or `"\t"` and a setting switches that case off. Space and tab stay trigger characters.

Alternatives considered:
- Drop `" "` and `"\t"` from the trigger characters: the list after `Log    ` or `Library    ` and while typing keyword names with spaces would be gone too.
- Let RobotCode's <kbd>Tab</kbd> binding insert spaces without counting as typing: helps only VS Code and only the <kbd>Tab</kbd> key; typed spaces and PyCharm would still open the list.
- Filter in the VS Code client: PyCharm would keep the problem.

### D2: The text before the cursor decides which setting applies

Only for a request with the trigger kind `TriggerCharacter` and the character `" "` or `"\t"`, the text of the line before the cursor is classified:

- only whitespace → indentation → `suggestOnIndentation`;
- ends with two spaces or a tab, with other text before it → separator after content → `suggestOnSeparator`;
- anything else, such as a single space after a word → unchanged.

Requests invoked by the user, by typing a letter, or by another trigger character are unchanged.

The user asked for a switch for the completion before arguments. It covers every separator after content, also the keyword after an assignment, the value of a setting and the `IN` of a `FOR` loop: these are the same typed separator, and a switch for arguments alone would need the completion's knowledge of the cell and still leave the list opening at the other separators. Hence the name `suggestOnSeparator`.

### D3: Defaults and place of the settings

`robotcode.completion.suggestOnIndentation` defaults to `false`, `robotcode.completion.suggestOnSeparator` to `true` (decided by the user). Both go into the category Editing next to the other completion settings, with scope `resource`, and into `CompletionConfig` as `suggest_on_indentation` and `suggest_on_separator`. Their descriptions say in one sentence when the list opens by itself.

### D4: The signature help is unchanged

The signature help after spaces or a tab is the counterpart of other languages' signature help after a comma. Neither setting affects it.

### D5: PyCharm follows VS Code

The Editing page gets "Suggest on indentation" and "Suggest on separator" in the group Completion, after "Hide deprecated keywords", with their own comments. They are stored per project like the other completion settings and sent as `robotcode.completion.suggestOnIndentation` and `robotcode.completion.suggestOnSeparator`, so the default tree still equals VS Code's defaults.

### D6: Tests

A new module calls `robot_completion.collect` and `robot_signature_help.collect` with the context of each scenario and switches the settings by replacing `get_config`, as `test_private_keywords.py` does. One check in the VS Code harness covers the real <kbd>Tab</kbd> and the letter typed after it. PyCharm gets its settings tree tests.

## Risks / Trade-offs

- [Users who relied on the list after indenting] → it comes back with `suggestOnIndentation`, and <kbd>Ctrl+Space</kbd> or a letter opens it anyway.
- [The quick suggestions for Robot Framework files might not fire on a letter] → task 4.2 checks it; if they don't, that's a separate finding, since today the space opened the list instead.
