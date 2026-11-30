# Design: failed-loads-not-from-cache

## Context

See proposal.md for the problem. Verified facts:

- **Libraries.** `_get_library_libdoc` (`imports_manager.py`) reads the disk cache only for a meta without errors. It skips a stored entry whose `meta.has_errors` is set (`imports_manager.py:1900`, `imports_manager.py:1906`). Before saving a fresh result it sets `meta.has_errors = bool(result.errors)` (`imports_manager.py:1959`).
- **Variable files.** `_get_variables_libdoc` reads a stored entry whenever `entry.meta == meta`, and saves every result, without setting `has_errors` (`imports_manager.py:2122`, `imports_manager.py:2164`). `LibraryMetaData.has_errors` is a dataclass field that takes part in `==`, so a stored meta with `has_errors` set would not match a fresh one.
- **Namespace cache.** A namespace with failed imports is not stored (`imports_manager.py:940`), so the analysis of the suite is rebuilt in the next session. The failed result only comes back through the variable-file entry of the disk cache.
- **Observed** with `robotcode analyze code` (RobotCode from main):
  - A suite imports `Variables ./mode_vars.py`, whose `get_variables` reads `mode.txt`, and `Library ./ConfigLib.py`, whose `__init__` reads `config.txt`. Neither text file exists.
  - The first run reports both imports with `ImportContainsErrors`, plus `VariableNotFound` and `KeywordNotFound`.
  - After both text files are created, the second run reports only the variable file and `VariableNotFound`.
  - After deleting `.robotcode_cache`, nothing is reported.
  - The same happens with a variable file and a library that import a module that is installed only later.
- **Tests.** `test_library_loading.py` tests the disk cache with a second `ImportsManager` on the same folder as the next session (`_create_imports_manager`). It counts loads with `mocker.spy(next_session, "_run_in_subprocess")`. `_write_trusted` gives a file a timestamp that the cache accepts. `test_argument_sets_are_stored_separately` and `test_variable_file_argument_sets_are_stored_separately` already check that loads without errors come from the disk cache (`loads.call_count == 0`).

## Goals / Non-Goals

**Goals:**
- Variable files behave like libraries: a failed load is loaded again in the next session.

**Non-Goals:**
- Loading a failed library or variable file again within the same session, for example in the language server right after a package is installed. Within a session the result is kept until a file changes, as `library-imports` already requires.
- Timed-out and exited loads, which are not written to the disk cache at all.
- Changing what is written to the disk cache. Results with errors stay stored, as for libraries, but they are not used.

## Decisions

### D1: The same rule as for libraries

`_get_variables_libdoc` sets `meta.has_errors = bool(result.errors)` before `_save_import_cache` and skips a stored entry whose `meta.has_errors` is set, as `_get_library_libdoc` does. Both debug messages say that the stored entry is not used because its load reported errors; the library message said "errors in meta data", which the meta never had.

The explicit skip is what keeps a failed result out, since `has_errors` no longer takes part in `==` (D2).

Alternatives considered:
- Not writing results with errors to the disk cache. That would be a second rule next to the one for libraries, which write them and skip them.
- Clear the variable-file entries on a restart. That would also drop results without errors, which the cache is there to keep.

### D2: `has_errors` is not part of the equality of a meta

`LibraryMetaData.has_errors` becomes `field(default=False, compare=False)`. `validate_namespace_meta` compares the meta a stored namespace recorded with the meta of a loaded entry for the same file. `get_cached_variables_meta` and `get_cached_library_meta` return the first loaded entry with that cache key, whatever its arguments (`imports_manager.py:1028`, `imports_manager.py:1084`). With `has_errors` in `==`, a failed import of the same file, for example with other arguments, makes every suite that imports it without errors miss the namespace cache in each session. Found in review. Libraries already had this; D1 would bring it to variable files. A stored namespace never has a failed import, so its metas never have `has_errors` set, and both cache reads check `has_errors` explicitly (D1).

Alternative considered: ignore `has_errors` only in `validate_namespace_meta`. That would leave a field in `==` that no comparison wants.

## Risks / Trade-offs

- [A variable file that always fails is loaded again in every session] → Libraries already behave like this. A failed load is usually fast, and inside a session the result is kept.
- [Within a session, an import entry is dropped when no namespace refers to it any more, and is then loaded again instead of read from the disk cache] → Found in review. Measured, with the fix: three edits of a suite in the language server load the failing variable file no further time. One `robotcode analyze code` run over three suites loads the failing variable file and library once each. An entry is only dropped when no analysed file imports it any more, which `library-imports` allows ("while an analysed file imports"), and libraries already behave like this. Keeping failed results beyond that would need a second in-memory store.
