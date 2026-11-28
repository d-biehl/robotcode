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

`_get_variables_libdoc` sets `meta.has_errors = bool(result.errors)` before `_save_import_cache` and skips a stored entry whose `meta.has_errors` is set, with the same debug message as `_get_library_libdoc`.

Setting `has_errors` alone would already make the stored meta differ from a fresh one. The explicit skip makes the reason visible in the code and the log, as it is for libraries.

Alternatives considered:
- Not writing results with errors to the disk cache. That would be a second rule next to the one for libraries, which write them and skip them.
- Clear the variable-file entries on a restart. That would also drop results without errors, which the cache is there to keep.

## Risks / Trade-offs

- [A variable file that always fails is loaded again in every session] → Libraries already behave like this. A failed load is usually fast, and inside a session the result is kept.
