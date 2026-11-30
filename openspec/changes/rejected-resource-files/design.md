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

It looks only at the section headers and the statements directly in a section, where the lexer puts these tokens. It doesn't walk the bodies of keywords and tests, which every model doc build would otherwise pay for (found in review).

It stores it in a new field of `ResourceDoc`, `import_error: Optional[Error]`, with the message `Error in file '<source>' on line <lineno>: <token error>` and that source and line. The field goes into the disk cache with the doc, so a cached doc keeps it.

Alternatives considered:
- Run Robot Framework's `ErrorReporter`. It writes the non-fatal errors to Robot Framework's logger and has moved between modules and versions.
- Put it into `errors`. The analysed resource file would then report it a second time, next to `InvalidHeader`.
- Check the model in the resolver. The resolver only gets the doc, which may come from the disk cache without a model.

### D2: The resolver fails the import

`_import_resource` raises `DataError(import_error.message)` when the doc has an `import_error`. `_dispatch_import` then reports it at the import with `ResourceImportFailed` and records the failed import. Neither `_resources` nor the scope get the entry, which means none of the file's keywords, variables or imports, and no `ResourceEmpty`. An import of such a file from another resource file is reported at the importing file's import with `ImportContainsErrors`, as any failed import there.

The check comes after the circular self-import check. A refused resource file that imports itself through another file then gets the circular-import information in itself, as before, and not `ImportContainsErrors` for its own header (found in review).

The import keeps its entry in `_import_entries`, so going to the definition of the import and hovering over it still lead to the file that has to be fixed. `get_imported_resource_libdoc` and the references read `_import_entries`; the keyword lookup reads `_resources` (found in review).

Alternative considered: report the error but keep the entry in `_resources`. That would keep offering keywords that Robot Framework doesn't import.

### D3: Docs built from a suite model have their own cache key

`get_libdoc_from_model` gets `suite_model`. `NamespaceBuilder` passes `True` for every document type except `RESOURCE`, and the in-memory and disk caches of model docs then use the key `<source>` plus a suffix. The resource import (`get_resource_doc_from_document`) and the namespace of a resource file keep the key `<source>`. `remove_cached_resource_docs` removes both keys.

Without this, the doc of a `.robot` file analysed as a suite, built from the suite model where `*** Tasks ***` is valid, was stored under the same key and then read by the resource import. The import was accepted whenever the file had been analysed first (found in review, reproduced with `robotcode analyze code`). The suffix keeps one entry per model kind, so neither kind is parsed more often than today.

Alternatives considered:
- The resource import checks the resource model itself and the doc doesn't store `import_error`. Every resource import would then parse its file once per session, also when its doc comes from the disk cache.
- Suites don't store their own doc in the cache. Every namespace build of a suite would then build its doc again.

### D4: A fixed resource file is noticed

`FailedImport` stores the normalized path its file was found at (`source`, `None` when not found; `found` becomes a property of it). `Namespace._on_resources_changed` and the language server's `_on_resources_changed` (`parts/diagnostics.py`) also match the changed resource against the sources of the failed imports. So when the refused file is edited, its importers are analysed again. Before, both only looked at the imported resources, which a refused file is not one of (found in review, reproduced in the language server).

## Risks / Trade-offs

- [Docs in the disk cache of the same RobotCode version don't have the new slot] → The disk cache is cleared when the version changes. During development a stale cache is deleted (`.robotcode_cache`), as for other layout changes.
- [A project that imports such a file now sees errors and `KeywordNotFound` it didn't see before] → That is what Robot Framework does when the suite runs.
