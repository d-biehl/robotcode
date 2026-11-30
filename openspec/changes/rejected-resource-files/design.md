# Design: rejected-resource-files

## Context

See proposal.md for the problem. Verified facts:

- **Robot Framework, measured on 5.0, 6.0, 6.1, 7.0 and 7.5.**
  - A resource file with a `*** Test Cases ***` or `*** Tasks ***` section fails the import on every version.
  - A resource file with `*** Foo ***` fails it from 6.1 on. On 5.0 and 6.0, RF logs `Unrecognized section header '*** Foo ***'. …` and imports the file.
  - When the import fails, its keywords are not found at run time.
- **How Robot Framework decides.**
  - The resource lexer marks the section header with an error token. On 5.0 and 6.0 that is `FATAL ERROR` for a test or task section ("Resource file with 'Tasks' section is invalid.") and `ERROR` for an unrecognised header. From 6.1 on, both are `INVALID HEADER`.
  - The builder then raises `DataError` on the token it treats as fatal for resource files. On 5.0 and 6.0 that is `ErrorReporter.visit_Error` with `FATAL_ERROR` (`running/builder/parsers.py`). From 6.1 on it is `ResourceBuilder.build` with `ErrorReporter(raise_on_invalid_header=True)` on `INVALID_HEADER` (`running/builder/transformers.py`).
  - The message is `Error in file '<source>' on line <lineno>: <token error>` on every version.
  - `Token.INVALID_HEADER` exists from 6.1 on, `Token.FATAL_ERROR` on every supported version.
- **RobotCode.**
  - A `Resource` import gets its document from `get_resource_doc_from_document` (`imports_manager.py`). That parses the file with the resource lexer (`document_cache_helper.get_resource_model`) and builds the doc with `get_model_doc` (`library_doc.py`), or takes it from the disk cache.
  - `get_model_doc` runs RobotCode's `_MyResourceBuilder` with `visit`, not RF's `build`, so the `ErrorReporter` never runs.
  - `_import_resource` (`import_resolver.py`) builds the entry from the doc without looking at such errors. It reports `ResourceEmpty` when the doc has no keywords, variables or imports.
  - Errors in a doc's `errors` field are also reported in the analysed file itself (`namespace.py:863`), where the header already has `InvalidHeader`.
- **Mapping of #693.** An exception from `_import_resource` reaches `_dispatch_import`, which reports it at the import with `ResourceImportFailed` (a `DataError` is not one of RobotCode's codes) and records the failed import, so the namespace is not written to the namespace cache.
- **Observed today** (RobotCode from main):
  - `Resource    withtasks.robot` with tasks and keywords: no diagnostic at all, and its keyword is found.
  - `Resource    unknownheader.resource`: only `InvalidHeader` in the resource file, nothing at the import, and its keyword is found.

## Goals / Non-Goals

**Goals:**
- The import fails exactly when Robot Framework's builder would refuse the resource file because of a section header, with Robot Framework's message.

**Non-Goals:**
- Other problems in a resource file that Robot Framework only reports but imports anyway (for example a test setting in a resource file, or an unrecognised header on 5.0 and 6.0).
- JSON resource files and other formats that don't go through the resource lexer.
- The diagnostics of the resource file itself.

## Decisions

### D1: The doc records why Robot Framework would refuse the file

`get_model_doc` looks for the first token Robot Framework's builder treats as fatal for a resource file:
- from 6.1 on, a section header token of type `INVALID_HEADER`;
- before 6.1, a `FATAL_ERROR` token.

It stores it in a new field of `ResourceDoc`, `import_error: Optional[Error]`, with the message `Error in file '<source>' on line <lineno>: <token error>` and that source and line. The field goes into the disk cache with the doc, so a cached doc keeps it.

Alternatives considered:
- Run Robot Framework's `ErrorReporter`. It writes the non-fatal errors to Robot Framework's logger and has moved between modules and versions.
- Put it into `errors`. The analysed resource file would then report it a second time, next to `InvalidHeader`.
- Check the model in the resolver. The resolver only gets the doc, which may come from the disk cache without a model.

### D2: The resolver fails the import

`_import_resource` raises `DataError(import_error.message)` when the doc has an `import_error`, before it creates the entry. `_dispatch_import` then reports it at the import with `ResourceImportFailed` and records the failed import. No entry means none of the file's keywords, variables or imports, and no `ResourceEmpty`. An import of such a file from another resource file is reported at the importing file's import with `ImportContainsErrors`, as any failed import there.

Alternative considered: report the error but keep the entry. That would keep offering keywords that Robot Framework doesn't import.

## Risks / Trade-offs

- [Docs in the disk cache of the same RobotCode version don't have the new slot] → The disk cache is cleared when the version changes. During development a stale cache is deleted (`.robotcode_cache`), as for other layout changes.
- [A project that imports such a file now sees errors and `KeywordNotFound` it didn't see before] → That is what Robot Framework does when the suite runs.
