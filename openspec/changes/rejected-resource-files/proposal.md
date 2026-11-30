# Proposal: rejected-resource-files

## Why

Robot Framework refuses to import a resource file that contains a section a resource file can't have. Then the whole import fails, and none of the file's keywords, variables and imports are available. RobotCode doesn't know this. For a `.robot` file with a `*** Test Cases ***` or `*** Tasks ***` section and keywords, imported with `Resource`, it reports nothing at the import and finds the keywords, so the editor and `robotcode analyze code` show a clean suite while the run fails:

```
[ ERROR ] Error in file 's2.robot' on line 3: Error in file 'withtasks.robot' on line 1:
          Resource file with 'Tasks' section is invalid.
T  | FAIL |  No keyword with name 'Task Keyword' found.
```

For a file with only test cases it reports the warning `ResourceEmpty`, "is empty", which is not the reason. Since Robot Framework 6.1, an unrecognised section header such as `*** Foo ***` in a resource file fails the import the same way. RobotCode reports `InvalidHeader` in the resource file itself, but nothing at the import, and finds its keywords. Found while working on #693.

## What Changes

- A `Resource` import of a file that Robot Framework refuses because of a section is reported at the import as an error with the code `ResourceImportFailed` and Robot Framework's message, for example `Error in file '…/withtasks.robot' on line 1: Resource file with 'Tasks' section is invalid.` The file's keywords, variables and imports are not available to the importing file, so calls of its keywords are reported with `KeywordNotFound`, as at run time.
- Which sections Robot Framework refuses depends on its version, and RobotCode follows it:
  - a `*** Test Cases ***` or `*** Tasks ***` section on every supported version;
  - any unrecognised section header from Robot Framework 6.1 on.

  On 5.0 and 6.0 an unrecognised header only produces an error in the resource file, and the import works.
- Such an import no longer gets the warning `ResourceEmpty`.
- Unchanged: the diagnostics in the resource file itself (`InvalidHeader`), a `.robot` file with test cases opened or run as a suite, and resource files without such sections.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

- `import-failure-diagnostics`: a new requirement for a resource file that Robot Framework refuses to import.

## Impact

- `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`: `get_model_doc` records the reason Robot Framework would refuse the file, in a new field of `ResourceDoc`.
- `packages/robot/src/robotcode/robot/diagnostics/import_resolver.py`: `_import_resource` fails the import for such a document.
- Tests: `tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py`, on both analysis paths. No regression baseline imports such a file; checked during implementation.
- Affects the language server and `robotcode analyze code` alike. No docs, settings or client changes.
