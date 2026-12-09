# Design

## Context

See proposal.md for the motivation. The setup today, in `tests/robotcode/analyze/code/`:

- **`_problems`** in `test_code_analyzer_python_evaluation.py` writes the test's files and `sub/k.resource` into the given root with `write_project`, runs a `CodeAnalyzer` on that root, collects the problems of `suite.robot` and closes the imports manager's data cache. `test_code_analyzer_import_variables.py` imports it. All 55 tests of the two modules call it with their own `tmp_path`.
- **`no_cache_dir_from_the_environment`** in `tests/robotcode/conftest.py` removes `ROBOTCODE_CACHE_DIR` for the whole session. Its docstring says: "Tests that need the variable set it themselves."

The caches involved, in `packages/robot/src/robotcode/robot/diagnostics/`:

- **Cache folder:** `DocumentsCacheHelper.calc_cache_path` takes the workspace folder, or `cache_dir` of the analysis configuration, and `resolve_cache_base_path` in `data_cache.py` replaces it with `ROBOTCODE_CACHE_DIR` when the variable is set. `build_cache_dir` adds `.robotcode_cache/<Python version>/<Robot Framework version>`.
- **Import results:** `_save_import_cache` in `imports_manager.py` writes a library or variable file to the disk cache only when its file state is trusted, that is, at least `RACY_MTIME_EPSILON_NS` (2 s, `core/utils/path.py`) old. `BuiltIn` and `Easter` come from the installed Robot Framework and are trusted. The files that a test writes are younger and are loaded again in each test.
- **Namespaces:** a namespace is stored only for a trusted file state as well. The suites of these tests are always younger than 2 s and are analyzed fresh.

**Checked locally on 2026-12-09** with throw-away pytest plugins outside the repository:
- One plugin listed the calls of `ImportsManager._run_in_subprocess`. Both modules run together, Robot Framework 7.5: 163 imports. `BuiltIn` and `Easter` were loaded 55 times each, once per test. The rest were the tests' own files: `vars.py` 14 times, `MyLib.py` 8, `dyn.py` 8, and others.
- A second plugin gave each module one cache folder, first through `WorkspaceAnalysisConfig.cache_dir`, then through a module-scoped fixture that sets `ROBOTCODE_CACHE_DIR`. With either one, `BuiltIn` and `Easter` were loaded twice each, once per module, and all 55 tests passed. The times of the first variant are in proposal.md. The second one took 21.0 s on Robot Framework 7.5.
- A single test of `test_code_analyzer_import_variables.py` run alone passed with the fixture.

**Findings of the analysis on 2026-12-09, for the record.** Robot Framework 7.5, the same machine, the commit of 2026-10-23 (7e78d4725) against HEAD:

| | 7e78d4725 | HEAD |
|---|---|---|
| test time | 216.6 s, 5483 tests | 459.8 s to 488.1 s, 6616 tests |
| imports in a subprocess | 267, 77 s | 566, 173 s |
| language-server starts | 54 | 90 |

- 51 test modules are new since then, with 218 s. The largest:
  - `repl/test_sessions.py`: 60 s;
  - `test_code_analyzer_import_variables.py`: 42 s;
  - `test_hover_model.py`: 35 s;
  - `test_code_analyzer_python_evaluation.py`: 13.5 s;
  - `test_failed_import_codes.py`: 10.5 s.
- The modules that already existed take 56 s longer, mostly because of added tests.
- An import costs about the same as before: importing `imports_manager` in a new process took 0.19 s, against 0.18 s.
- The language server's start on the unchanged `data` workspace takes about 1 s longer than before (about 4 s against 3 s, in several modules and in both runs).

## Goals / Non-Goals

**Goals:**

- `BuiltIn` and `Easter` are loaded once per module, not once per test.
- Each test keeps analyzing its own project as before, and every assertion stays as it is.
- A single test, or any subset, still runs on its own.
- The tests behave the same on Linux, Windows and macOS.

**Non-Goals:**

- Changing a cache, or any other production code.
- One cache for the whole test session.
- The other slow spots named in proposal.md.

## Decisions

### `ROBOTCODE_CACHE_DIR` per module, from a fixture in a new conftest

`tests/robotcode/analyze/code/conftest.py` gets a fixture with `scope="module"`. It sets `ROBOTCODE_CACHE_DIR` with `pytest.MonkeyPatch.context()` to `tmp_path_factory.mktemp(...)` and removes it again after the module. The two modules use it through `pytestmark = pytest.mark.usefixtures(...)`. The fixture is not `autouse`, so the other modules of the folder keep a cache of their own in each test.

Alternatives considered:
- **A `cache_dir` parameter of `_problems`**, filled from a module-scoped fixture. Each of the 55 tests would have to take the fixture and pass it on. Also, `cache_dir` is documented as relative to the folder root, and an absolute path works there only through the path join.
- **An `autouse` fixture in each of the two modules.** Two copies of the same fixture, and `test_code_analyzer_import_variables.py` would have to import a fixture from the other module.
- **One cache for the session.** It would save the second load of `BuiltIn` and `Easter` too, about 0.6 s. But it would couple the two modules through the cache, and their order would matter.

### Leave the cache tests out

`test_code_analyzer_cache_imports.py` runs the analysis twice on the same project to test what the second run restores, and `test_code_analyzer_cache_cleanup.py` tests cleaning up the cache. They need a cache of their own in each test, and together they take only about 8.5 s.

## Risks / Trade-offs

- [A test reads a result that an earlier test of the module wrote] → Only trusted files reach the cache. These are the libraries of the installed Robot Framework, which are the same in every test. The tests' own files and suites are younger than 2 s and are never stored, so a test cannot see the result of another test's file. Task 2.1 also runs each module alone and a single test alone.
- [A future test of these modules expects an empty cache] → The docstring of the fixture says that the module shares the cache, and why.
- [`mocker.spy` on `library_doc._new_robot_variables` counts different calls with a filled cache] → Not seen: both tests passed with the shared cache on Robot Framework 5.0, 6.0, 7.2 and 7.5.
