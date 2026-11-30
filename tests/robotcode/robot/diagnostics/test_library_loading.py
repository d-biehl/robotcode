"""Tests for loading libraries and variable files for the analysis.

The loads run in a spawned process with the load library timeout, like the
language server and `robotcode analyze code` run them. Time limits are
generous for the process start on slow machines: a load that should finish
gets the default timeout, a hanging one a short timeout and a sleep well
beyond it, and the assertions only check "well below the sleep".
"""

import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Iterator, List, Optional, Tuple, TypeVar

import pytest
from pytest_mock import MockerFixture

from robotcode.core.documents_manager import DocumentsManager
from robotcode.core.lsp.types import FileChangeType, FileEvent
from robotcode.core.uri import Uri
from robotcode.core.utils.path import DiskInfo
from robotcode.robot.diagnostics.data_cache import CacheSection
from robotcode.robot.diagnostics.entities import LibraryImport
from robotcode.robot.diagnostics.errors import Error as DiagnosticError
from robotcode.robot.diagnostics.import_resolver import ImportResolver
from robotcode.robot.diagnostics.imports_manager import (
    ImportsManager,
    LibraryMetaData,
    LoadExitError,
    LoadTimeoutError,
)
from robotcode.robot.diagnostics.library_doc import (
    DEFAULT_LIBRARIES,
    IgnoreEasterEggLibraryWarning,
    LibraryDoc,
    VariablesDoc,
    get_library_doc,
    get_variables_doc,
)
from robotcode.robot.diagnostics.namespace_analyzer import _get_builtin_variables
from robotcode.robot.diagnostics.variable_scope import VariableScope
from robotcode.robot.utils import RF_VERSION

HANGING_SLEEP = 5

T = TypeVar("T")


def _create_imports_manager(
    root: Path, mocker: MockerFixture, ignore_arguments_for_library: Optional[List[str]] = None
) -> ImportsManager:
    document_cache_helper = mocker.MagicMock()
    document_cache_helper.get_languages_for_document.return_value = None

    return ImportsManager(
        DocumentsManager(),
        None,
        document_cache_helper,
        root,
        {},
        [],
        None,
        [],
        [],
        ignore_arguments_for_library or [],
        [],
        root,
    )


@pytest.fixture
def imports_manager(tmp_path: Path, mocker: MockerFixture) -> Iterator[ImportsManager]:
    manager = _create_imports_manager(tmp_path, mocker)
    yield manager

    manager.data_cache.close()


class _Sentinel:
    """Stands in for a namespace: the import entries live while it is referenced."""


def _write_hanging_module(path: Path, marker: Path) -> None:
    path.write_text(
        "import time\n"
        "from pathlib import Path\n"
        f"time.sleep({HANGING_SLEEP})\n"
        f"Path({str(marker)!r}).write_text('written')\n"
        "\n"
        "def hanging_keyword():\n"
        "    pass\n",
        encoding="utf-8",
    )


class TestHardTimeout:
    def test_hanging_library_is_stopped_at_the_timeout(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        marker = tmp_path / "marker.txt"
        library = tmp_path / "HangingLib.py"
        _write_hanging_module(library, marker)
        imports_manager.load_library_timeout = 1

        start = time.monotonic()
        with pytest.raises(LoadTimeoutError) as exc_info:
            imports_manager._run_in_subprocess(
                get_library_doc,
                (str(library), (), str(tmp_path), str(tmp_path), None, None),
                "Loading library 'HangingLib'",
            )
        elapsed = time.monotonic() - start

        assert isinstance(exc_info.value, RuntimeError)
        assert str(exc_info.value).startswith("Loading library 'HangingLib' timed out after 1 second.")
        assert "ROBOTCODE_LOAD_LIBRARY_TIMEOUT" in str(exc_info.value)
        assert elapsed < HANGING_SLEEP - 1

        time.sleep(max(0.0, HANGING_SLEEP + 1 - (time.monotonic() - start)))
        assert not marker.exists()

    def test_library_that_loads_in_time_returns_its_documentation(
        self, imports_manager: ImportsManager, tmp_path: Path
    ) -> None:
        result = imports_manager._run_in_subprocess(
            get_library_doc,
            ("Collections", (), str(tmp_path), str(tmp_path), None, None),
            "Loading library 'Collections'",
        )

        assert not result.errors
        assert "Append To List" in [kw.name for kw in result.keywords]

    def test_timeout_beyond_the_wait_limit_still_loads(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        imports_manager.load_library_timeout = 100_000_000

        result = imports_manager._run_in_subprocess(
            get_library_doc,
            ("Collections", (), str(tmp_path), str(tmp_path), None, None),
            "Loading library 'Collections'",
        )

        assert not result.errors
        assert "Append To List" in [kw.name for kw in result.keywords]

    @pytest.mark.parametrize("code", ["import os\nos._exit(3)\n", "import sys\nsys.exit(3)\n"])
    def test_process_that_ends_without_a_result_names_its_exit_code(
        self, imports_manager: ImportsManager, tmp_path: Path, code: str
    ) -> None:
        library = tmp_path / "ExitingLib.py"
        library.write_text(code, encoding="utf-8")

        start = time.monotonic()
        with pytest.raises(LoadExitError, match="exit code 3") as exc_info:
            imports_manager._run_in_subprocess(
                get_library_doc,
                (str(library), (), str(tmp_path), str(tmp_path), None, None),
                "Loading library 'ExitingLib'",
            )

        assert not isinstance(exc_info.value, LoadTimeoutError)
        assert time.monotonic() - start < imports_manager.load_library_timeout - 2

    def test_exception_of_the_worker_is_raised_with_its_type(
        self, imports_manager: ImportsManager, tmp_path: Path
    ) -> None:
        with pytest.raises(IgnoreEasterEggLibraryWarning):
            imports_manager._run_in_subprocess(
                get_library_doc,
                ("antigravity", (), str(tmp_path), str(tmp_path), None, None),
                "Loading library 'antigravity'",
            )

    def test_hanging_variable_file_is_stopped_at_the_timeout(
        self, imports_manager: ImportsManager, tmp_path: Path
    ) -> None:
        variables = tmp_path / "hanging_vars.py"
        _write_hanging_module(variables, tmp_path / "vars_marker.txt")
        imports_manager.load_library_timeout = 1

        start = time.monotonic()
        with pytest.raises(LoadTimeoutError, match=r"timed out after 1 second\."):
            imports_manager._run_in_subprocess(
                get_variables_doc,
                (str(variables), (), str(tmp_path), str(tmp_path), None, None),
                "Loading variables 'hanging_vars.py'",
            )

        assert time.monotonic() - start < HANGING_SLEEP - 1


def _write_switched_module(path: Path, switch: Path) -> None:
    """A module that blocks at import unless the switch file exists."""
    path.write_text(
        "import time\n"
        "from pathlib import Path\n"
        f"if not Path({str(switch)!r}).exists():\n"
        f"    time.sleep({HANGING_SLEEP})\n"
        "\n"
        "SWITCHED_VARIABLE = 'value'\n"
        "\n"
        "def switched_keyword():\n"
        "    pass\n",
        encoding="utf-8",
    )


def _assert_timeout_result(results: List[Any], source: Path, code: str) -> None:
    for doc, meta in results:
        assert meta is None
        assert doc.errors is not None
        assert len(doc.errors) == 1
        assert "timed out after 1 second." in doc.errors[0].message
        assert doc.errors[0].type_name == code
        assert doc.errors[0].source is None
        assert Path(doc.source).samefile(source)


class TestTimedOutLoadIsKept:
    """Loads are counted at `_run_in_subprocess`, one process per load: a process that is ended at a short
    timeout may not even reach the module code on a busy machine."""

    def test_library(self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture) -> None:
        switch = tmp_path / "fast"
        library = tmp_path / "SwitchedLib.py"
        _write_switched_module(library, switch)
        imports_manager.load_library_timeout = 1
        loads = mocker.spy(imports_manager, "_run_in_subprocess")
        sentinel = _Sentinel()

        results = [
            imports_manager.get_libdoc_for_library_import_with_meta(str(library), (), str(tmp_path), sentinel=sentinel)
            for _ in range(2)
        ]

        assert loads.call_count == 1
        _assert_timeout_result(results, library, DiagnosticError.LIBRARY_TIMEOUT_ERROR)
        meta = imports_manager.get_library_meta(str(library), str(tmp_path))[0]
        assert meta is not None
        assert (
            imports_manager.data_cache.read_entry(CacheSection.LIBRARY, meta.cache_key, LibraryMetaData, LibraryDoc)
            is None
        )

        imports_manager.did_change_watched_files(
            None, [FileEvent(uri=str(Uri.from_path(library)), type=FileChangeType.CHANGED)]
        )
        imports_manager.get_libdoc_for_library_import_with_meta(str(library), (), str(tmp_path), sentinel=sentinel)

        assert loads.call_count == 2

        switch.touch()
        next_session = _create_imports_manager(tmp_path, mocker)
        try:
            doc, _ = next_session.get_libdoc_for_library_import_with_meta(
                str(library), (), str(tmp_path), sentinel=sentinel
            )
        finally:
            next_session.data_cache.close()

        assert not doc.errors
        assert "Switched Keyword" in [kw.name for kw in doc.keywords]

    def test_variable_file(self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture) -> None:
        switch = tmp_path / "fast"
        variables = tmp_path / "switched_vars.py"
        _write_switched_module(variables, switch)
        imports_manager.load_library_timeout = 1
        loads = mocker.spy(imports_manager, "_run_in_subprocess")
        sentinel = _Sentinel()

        results = [
            imports_manager.get_libdoc_for_variables_import_with_meta(
                str(variables), (), str(tmp_path), sentinel=sentinel
            )
            for _ in range(2)
        ]

        assert loads.call_count == 1
        _assert_timeout_result(results, variables, DiagnosticError.VARIABLES_TIMEOUT_ERROR)
        meta = imports_manager.get_variables_meta(str(variables), str(tmp_path))[0]
        assert meta is not None
        assert (
            imports_manager.data_cache.read_entry(CacheSection.VARIABLES, meta.cache_key, LibraryMetaData, VariablesDoc)
            is None
        )

        imports_manager.did_change_watched_files(
            None, [FileEvent(uri=str(Uri.from_path(variables)), type=FileChangeType.CHANGED)]
        )
        imports_manager.get_libdoc_for_variables_import_with_meta(str(variables), (), str(tmp_path), sentinel=sentinel)

        assert loads.call_count == 2

        switch.touch()
        next_session = _create_imports_manager(tmp_path, mocker)
        try:
            doc, _ = next_session.get_libdoc_for_variables_import_with_meta(
                str(variables), (), str(tmp_path), sentinel=sentinel
            )
        finally:
            next_session.data_cache.close()

        assert not doc.errors
        assert any("SWITCHED_VARIABLE" in v.name for v in doc.variables)


def _resolve_imports(imports_manager: ImportsManager, suite: Path, imports: List[Any]) -> Any:
    scope = VariableScope(
        command_line=imports_manager.get_command_line_variables(),
        builtin=_get_builtin_variables(),
    )
    return ImportResolver(imports_manager, str(suite), scope, sentinel=_Sentinel()).resolve(imports)


def _library_import(suite: Path, name: str, args: Any = ()) -> LibraryImport:
    return LibraryImport(
        line_no=2,
        col_offset=0,
        end_line_no=2,
        end_col_offset=40,
        source=str(suite),
        name=name,
        name_token=None,
        args=args,
    )


class TestTimedOutImportInTheAnalysis:
    def test_import_reports_the_timeout_and_keeps_the_namespace_out_of_the_cache(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        _write_hanging_module(tmp_path / "HangingLib.py", tmp_path / "marker.txt")
        suite = tmp_path / "suite.robot"
        suite.write_text("*** Settings ***\nLibrary    HangingLib.py\n", encoding="utf-8")
        # the default libraries load with the default timeout, only the hanging library meets the short one
        for library in DEFAULT_LIBRARIES:
            imports_manager.get_libdoc_for_library_import_with_meta(library, (), str(tmp_path))
        imports_manager.load_library_timeout = 1
        imp = _library_import(suite, "HangingLib.py")

        resolved = _resolve_imports(imports_manager, suite, [imp])

        diagnostics = [d for d in resolved.diagnostics if d.range == imp.range]
        assert len(diagnostics) == 1
        assert diagnostics[0].code == DiagnosticError.LIBRARY_TIMEOUT_ERROR
        assert diagnostics[0].message == (
            "Loading library 'HangingLib.py' with args () timed out after 1 second. "
            "The import may be slow or blocked. "
            "If required, increase the timeout by setting the ROBOTCODE_LOAD_LIBRARY_TIMEOUT environment variable."
        )
        assert resolved.dependency_metas["lib:HangingLib.py"] is None

        namespace = mocker.MagicMock()
        namespace.dependency_metas = resolved.dependency_metas
        # only the meta of the timed out library keeps the namespace out of the cache here
        namespace.failed_imports = []
        assert imports_manager.build_namespace_meta(str(suite), namespace, DiskInfo(100, 17)) is None

        namespace.dependency_metas = {
            **resolved.dependency_metas,
            "lib:HangingLib.py": resolved.dependency_metas["lib:robot.libraries.BuiltIn"],
        }
        assert imports_manager.build_namespace_meta(str(suite), namespace, DiskInfo(100, 17)) is not None


class TestLoadedMetaByCacheKey:
    """The namespace cache finds a loaded file by the cache key of its meta, not by its import name."""

    @pytest.mark.parametrize("kind", ["library", "variables"])
    def test_files_with_the_same_import_name_are_found_by_their_cache_key(
        self, imports_manager: ImportsManager, tmp_path: Path, kind: str
    ) -> None:
        sentinel = _Sentinel()
        metas = []
        for folder in (tmp_path / "a", tmp_path / "b"):
            folder.mkdir()
            (folder / "same.py").write_text("def kw():\n    pass\n", encoding="utf-8")
            if kind == "library":
                _, meta = imports_manager.get_libdoc_for_library_import_with_meta(
                    "same.py", (), str(folder), sentinel=sentinel
                )
            else:
                _, meta = imports_manager.get_libdoc_for_variables_import_with_meta(
                    "same.py", (), str(folder), sentinel=sentinel
                )
            assert meta is not None
            metas.append(meta)

        find = (
            imports_manager.get_cached_library_meta if kind == "library" else imports_manager.get_cached_variables_meta
        )
        assert [find(meta.cache_key) for meta in metas] == metas


STRICT_LIB = """\
class StrictLib:
    def __init__(self, mode="default"):
        if mode not in ("default", "a"):
            raise ValueError(f"unknown mode {mode!r}")

    def strict_keyword(self):
        pass
"""

REQUIRED_ARGUMENT_LIB = """\
class RequiredArgumentLib:
    def __init__(self, mode):
        self.mode = mode

    def required_keyword(self):
        pass
"""


def _load_library(imports_manager: ImportsManager, tmp_path: Path, library: Path, args: Any) -> LibraryDoc:
    result: LibraryDoc = imports_manager._run_in_subprocess(
        get_library_doc,
        (str(library), args, str(tmp_path), str(tmp_path), None, None),
        f"Loading library {library.name!r}",
    )
    return result


class TestLoadWithoutArguments:
    @pytest.mark.parametrize("args", [("bogus",), ("a", "b", "c"), ("${NOT_KNOWN}",)])
    def test_retry_without_arguments_is_marked(
        self, imports_manager: ImportsManager, tmp_path: Path, args: Any
    ) -> None:
        library = tmp_path / "StrictLib.py"
        library.write_text(STRICT_LIB, encoding="utf-8")

        doc = _load_library(imports_manager, tmp_path, library, args)

        assert doc.loaded_without_arguments is True
        assert doc.errors
        assert "Strict Keyword" in [kw.name for kw in doc.keywords]

    def test_initialization_error_is_kept(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        library = tmp_path / "StrictLib.py"
        library.write_text(STRICT_LIB, encoding="utf-8")

        doc = _load_library(imports_manager, tmp_path, library, ("bogus",))

        assert doc.errors is not None
        assert any("unknown mode 'bogus'" in e.message for e in doc.errors)

    def test_load_without_import_arguments_is_not_marked(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        library = tmp_path / "StrictLib.py"
        library.write_text(STRICT_LIB, encoding="utf-8")

        doc = _load_library(imports_manager, tmp_path, library, ())

        assert doc.loaded_without_arguments is False
        assert not doc.errors

    def test_failing_retry_is_not_marked(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        library = tmp_path / "RequiredArgumentLib.py"
        library.write_text(REQUIRED_ARGUMENT_LIB, encoding="utf-8")

        doc = _load_library(imports_manager, tmp_path, library, ("${NOT_KNOWN}",))

        assert doc.loaded_without_arguments is False
        assert doc.errors
        assert len(doc.keywords) == 0


class TestLoadWithoutArgumentsInTheAnalysis:
    def test_import_reports_the_information_after_the_error(
        self, imports_manager: ImportsManager, tmp_path: Path
    ) -> None:
        (tmp_path / "StrictLib.py").write_text(STRICT_LIB, encoding="utf-8")
        suite = tmp_path / "suite.robot"
        suite.write_text("*** Settings ***\nLibrary    StrictLib.py    bogus\n", encoding="utf-8")
        imp = _library_import(suite, "StrictLib.py", ("bogus",))

        resolved = _resolve_imports(imports_manager, suite, [imp])

        codes = [d.code for d in resolved.diagnostics if d.range == imp.range]
        assert codes[-1] == DiagnosticError.LIBRARY_LOADED_WITHOUT_ARGUMENTS
        assert len(codes) > 1
        assert "Strict Keyword" in [kw.name for kw in resolved.import_entries[imp].library_doc.keywords]

    def test_library_whose_arguments_are_ignored_reports_no_information(
        self, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        (tmp_path / "StrictLib.py").write_text(STRICT_LIB, encoding="utf-8")
        suite = tmp_path / "suite.robot"
        suite.write_text("*** Settings ***\nLibrary    StrictLib.py    bogus\n", encoding="utf-8")
        imp = _library_import(suite, "StrictLib.py", ("bogus",))
        manager = _create_imports_manager(tmp_path, mocker, ignore_arguments_for_library=["StrictLib"])
        try:
            resolved = _resolve_imports(manager, suite, [imp])
        finally:
            manager.data_cache.close()

        assert not [d for d in resolved.diagnostics if d.code == DiagnosticError.LIBRARY_LOADED_WITHOUT_ARGUMENTS]
        assert "Strict Keyword" in [kw.name for kw in resolved.import_entries[imp].library_doc.keywords]


NO_ARGUMENT_LIB = """\
class NoArgumentLib:
    def no_argument_keyword(self):
        pass
"""

MODE_LIB = """\
class ModeLib:
    def __init__(self, mode="a"):
        self.mode = mode

    def get_keyword_names(self):
        return [f"Mode {self.mode.upper()} Keyword"]

    def run_keyword(self, name, args, kwargs=None):
        pass
"""

MODE_VARIABLES = """\
def get_variables(mode="a"):
    return {"MODE": mode}
"""


def _write_trusted(path: Path, text: str) -> None:
    """Write a file whose state is old enough to be stored in the disk cache."""
    path.write_text(text, encoding="utf-8")
    old = time.time() - 60
    os.utime(path, (old, old))


def _library_keywords(imports_manager: ImportsManager, tmp_path: Path, library: Path, args: Any) -> List[str]:
    doc, _ = imports_manager.get_libdoc_for_library_import_with_meta(
        str(library), args, str(tmp_path), sentinel=_Sentinel()
    )
    return [kw.name for kw in doc.keywords]


class TestCachePerArguments:
    def test_arguments_that_differ_from_a_stored_entry_are_loaded_with_them(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        library = tmp_path / "NoArgumentLib.py"
        _write_trusted(library, NO_ARGUMENT_LIB)
        imports_manager.get_libdoc_for_library_import_with_meta(str(library), (), str(tmp_path), sentinel=_Sentinel())

        doc, _ = imports_manager.get_libdoc_for_library_import_with_meta(
            str(library), ("extra",), str(tmp_path), sentinel=_Sentinel()
        )

        assert doc.errors is not None
        assert any("expected 0 arguments, got 1" in e.message for e in doc.errors)
        assert doc.loaded_without_arguments is True

        next_session = _create_imports_manager(tmp_path, mocker)
        try:
            doc, _ = next_session.get_libdoc_for_library_import_with_meta(
                str(library), ("extra",), str(tmp_path), sentinel=_Sentinel()
            )
        finally:
            next_session.data_cache.close()

        assert doc.errors is not None
        assert any("expected 0 arguments, got 1" in e.message for e in doc.errors)

    def test_argument_sets_are_stored_separately(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        library = tmp_path / "ModeLib.py"
        _write_trusted(library, MODE_LIB)

        assert _library_keywords(imports_manager, tmp_path, library, ("a",)) == ["Mode A Keyword"]
        assert _library_keywords(imports_manager, tmp_path, library, ("b",)) == ["Mode B Keyword"]

        next_session = _create_imports_manager(tmp_path, mocker)
        loads = mocker.spy(next_session, "_run_in_subprocess")
        try:
            assert _library_keywords(next_session, tmp_path, library, ("b",)) == ["Mode B Keyword"]
            assert _library_keywords(next_session, tmp_path, library, ("a",)) == ["Mode A Keyword"]
        finally:
            next_session.data_cache.close()

        assert loads.call_count == 0

    def test_library_whose_arguments_are_ignored_has_one_entry(self, tmp_path: Path, mocker: MockerFixture) -> None:
        library = tmp_path / "ModeLib.py"
        _write_trusted(library, MODE_LIB)
        manager = _create_imports_manager(tmp_path, mocker, ignore_arguments_for_library=["ModeLib"])
        try:
            assert _library_keywords(manager, tmp_path, library, ("b",)) == ["Mode A Keyword"]
            meta = manager.get_library_meta(str(library), str(tmp_path))[0]
            assert meta is not None
            assert manager.data_cache.read_entry(CacheSection.LIBRARY, meta.cache_key, LibraryMetaData, LibraryDoc)
        finally:
            manager.data_cache.close()

    def test_variable_file_argument_sets_are_stored_separately(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        variables = tmp_path / "mode_vars.py"
        _write_trusted(variables, MODE_VARIABLES)

        def mode(manager: ImportsManager, args: Any) -> Any:
            doc, _ = manager.get_libdoc_for_variables_import_with_meta(
                str(variables), args, str(tmp_path), sentinel=_Sentinel()
            )
            return next(str(v.value) for v in doc.variables if v.name == "${MODE}")

        assert mode(imports_manager, ("x",)) == "x"
        assert mode(imports_manager, ("y",)) == "y"

        next_session = _create_imports_manager(tmp_path, mocker)
        loads = mocker.spy(next_session, "_run_in_subprocess")
        try:
            assert mode(next_session, ("y",)) == "y"
            assert mode(next_session, ("x",)) == "x"
        finally:
            next_session.data_cache.close()

        assert loads.call_count == 0


FILE_MODE_VARIABLES = """\
from pathlib import Path


def get_variables():
    return {"MODE": Path(__file__).with_name("mode.txt").read_text(encoding="utf-8").strip()}
"""

CONFIG_LIB = """\
from pathlib import Path


class ConfigLib:
    def __init__(self):
        self.config = Path(__file__).with_name("config.txt").read_text(encoding="utf-8")

    def config_keyword(self):
        pass
"""


class TestFailedLoadIsLoadedAgain:
    """A load with errors comes from a new load in the next session, not from the disk cache."""

    @staticmethod
    def _variables(manager: ImportsManager, tmp_path: Path, variables: Path, args: Any = ()) -> VariablesDoc:
        doc, _ = manager.get_libdoc_for_variables_import_with_meta(
            str(variables), args, str(tmp_path), sentinel=_Sentinel()
        )
        return doc

    @staticmethod
    def _library(manager: ImportsManager, tmp_path: Path, library: Path) -> LibraryDoc:
        doc, _ = manager.get_libdoc_for_library_import_with_meta(str(library), (), str(tmp_path), sentinel=_Sentinel())
        return doc

    @staticmethod
    def _stored_with_errors(manager: ImportsManager, tmp_path: Path, path: Path, library: bool = False) -> bool:
        if library:
            meta = manager.get_library_meta(str(path), str(tmp_path))[0]
            section, doc_type = CacheSection.LIBRARY, LibraryDoc
        else:
            meta = manager.get_variables_meta(str(path), str(tmp_path))[0]
            section, doc_type = CacheSection.VARIABLES, VariablesDoc
        assert meta is not None
        entry = manager.data_cache.read_entry(section, meta.cache_key_for_args(()), LibraryMetaData, doc_type)
        return entry is not None and entry.meta is not None and entry.meta.has_errors

    @staticmethod
    def _next_session(tmp_path: Path, mocker: MockerFixture, load: Callable[[ImportsManager], T]) -> Tuple[T, int]:
        next_session = _create_imports_manager(tmp_path, mocker)
        loads = mocker.spy(next_session, "_run_in_subprocess")
        try:
            result = load(next_session)
        finally:
            next_session.data_cache.close()
        return result, loads.call_count

    def test_variable_file_whose_missing_file_was_created(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        variables = tmp_path / "mode_vars.py"
        _write_trusted(variables, FILE_MODE_VARIABLES)
        assert self._variables(imports_manager, tmp_path, variables).errors
        assert self._stored_with_errors(imports_manager, tmp_path, variables)

        (tmp_path / "mode.txt").write_text("a\n", encoding="utf-8")
        doc, load_count = self._next_session(tmp_path, mocker, lambda m: self._variables(m, tmp_path, variables))

        assert not doc.errors
        assert [str(v.value) for v in doc.variables if v.name == "${MODE}"] == ["a"]
        assert load_count == 1

    def test_variable_file_whose_missing_module_was_installed(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        site = tmp_path / "site"
        site.mkdir()
        monkeypatch.syspath_prepend(str(site))
        module = f"helper_{uuid.uuid4().hex[:8]}"
        variables = tmp_path / "vars.py"
        _write_trusted(variables, f"import {module}\n\nA = {module}.VALUE\n")
        assert self._variables(imports_manager, tmp_path, variables).errors
        assert self._stored_with_errors(imports_manager, tmp_path, variables)

        (site / f"{module}.py").write_text("VALUE = 1\n", encoding="utf-8")
        doc, load_count = self._next_session(tmp_path, mocker, lambda m: self._variables(m, tmp_path, variables))

        assert not doc.errors
        assert load_count == 1

    def test_library_whose_missing_file_was_created(
        self, imports_manager: ImportsManager, tmp_path: Path, mocker: MockerFixture
    ) -> None:
        library = tmp_path / "ConfigLib.py"
        _write_trusted(library, CONFIG_LIB)
        assert self._library(imports_manager, tmp_path, library).errors
        assert self._stored_with_errors(imports_manager, tmp_path, library, library=True)

        (tmp_path / "config.txt").write_text("x\n", encoding="utf-8")
        doc, load_count = self._next_session(tmp_path, mocker, lambda m: self._library(m, tmp_path, library))

        assert not doc.errors
        assert load_count == 1


ARGUMENT_MODE_VARIABLES = """\
def get_variables(mode):
    if mode == "bad":
        raise ValueError("unknown mode")
    return {"MODE": mode}
"""


class TestFailedLoadOfTheSameFile:
    """A failed load doesn't change the meta a stored namespace is checked against (`validate_namespace_meta`)."""

    def test_variable_file(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        variables = tmp_path / "mode_vars.py"
        _write_trusted(variables, ARGUMENT_MODE_VARIABLES)
        sentinel = _Sentinel()

        bad_doc, bad_meta = imports_manager.get_libdoc_for_variables_import_with_meta(
            str(variables), ("bad",), str(tmp_path), sentinel=sentinel
        )
        _, good_meta = imports_manager.get_libdoc_for_variables_import_with_meta(
            str(variables), ("good",), str(tmp_path), sentinel=sentinel
        )

        assert bad_doc.errors
        assert bad_meta is not None
        assert bad_meta.has_errors
        assert good_meta is not None
        assert not good_meta.has_errors
        assert imports_manager.get_cached_variables_meta(good_meta.cache_key) == good_meta

    def test_library(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        library = tmp_path / "ModeLib.py"
        _write_trusted(library, MODE_LIB.replace("self.mode = mode", 'assert mode != "bad"\n        self.mode = mode'))
        sentinel = _Sentinel()

        bad_doc, bad_meta = imports_manager.get_libdoc_for_library_import_with_meta(
            str(library), ("bad",), str(tmp_path), sentinel=sentinel
        )
        _, good_meta = imports_manager.get_libdoc_for_library_import_with_meta(
            str(library), ("b",), str(tmp_path), sentinel=sentinel
        )

        assert bad_doc.errors
        assert bad_meta is not None
        assert bad_meta.has_errors
        assert good_meta is not None
        assert not good_meta.has_errors
        assert imports_manager.get_cached_library_meta(good_meta.cache_key) == good_meta


class TestImportThatEndsEarly:
    @pytest.mark.parametrize(
        ("file_name", "kind", "code"),
        [
            ("ExitingLib.py", "library", DiagnosticError.LIBRARY_EXIT_ERROR),
            ("exiting_vars.py", "variables", DiagnosticError.VARIABLES_EXIT_ERROR),
        ],
    )
    def test_is_reported_with_its_own_code(
        self, imports_manager: ImportsManager, tmp_path: Path, file_name: str, kind: str, code: str
    ) -> None:
        path = tmp_path / file_name
        path.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        get = (
            imports_manager.get_libdoc_for_library_import_with_meta
            if kind == "library"
            else imports_manager.get_libdoc_for_variables_import_with_meta
        )

        doc, meta = get(str(path), (), str(tmp_path), sentinel=_Sentinel())

        assert meta is None
        assert doc.errors is not None
        assert len(doc.errors) == 1
        assert doc.errors[0].type_name == code
        assert doc.errors[0].message.endswith(
            "failed: the import ended with exit code 0 before it finished, "
            "for example through sys.exit() or a crash in the imported code."
        )
        assert "process" not in doc.errors[0].message


class TestExpectedLoadErrorsAreNotLogged:
    """A timeout and an import that ends early become diagnostics; logging them as well printed RobotCode's own
    traceback on stderr, where no logging is set up."""

    def test_timeout(self, imports_manager: ImportsManager, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
        library = tmp_path / "HangingLib.py"
        _write_hanging_module(library, tmp_path / "marker.txt")
        imports_manager.load_library_timeout = 1
        caplog.set_level(logging.DEBUG)

        with pytest.raises(LoadTimeoutError):
            imports_manager._run_in_subprocess(
                get_library_doc,
                (str(library), (), str(tmp_path), str(tmp_path), None, None),
                "Loading library 'HangingLib'",
            )

        assert not [record for record in caplog.records if record.exc_info]

    def test_import_that_ends_early(
        self, imports_manager: ImportsManager, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        library = tmp_path / "ExitingLib.py"
        library.write_text("import sys\nsys.exit(3)\n", encoding="utf-8")
        caplog.set_level(logging.DEBUG)

        with pytest.raises(LoadExitError):
            imports_manager._run_in_subprocess(
                get_library_doc,
                (str(library), (), str(tmp_path), str(tmp_path), None, None),
                "Loading library 'ExitingLib'",
            )

        assert not [record for record in caplog.records if record.exc_info]


ISSUE_LIB = """\
class MyLibKeywords:
    ROBOT_AUTO_KEYWORDS = True

    def do_greeting(self, name: str) -> str:
        return f"Hello, {name}!"
"""

DECORATED_LIB = """\
from robot.api.deco import keyword, library


@library
class Other:
    @keyword
    def greet(self):
        pass
"""

TWO_MARKED_CLASSES_LIB = """\
class First:
    ROBOT_AUTO_KEYWORDS = True

    def first_keyword(self):
        pass


class Second:
    ROBOT_AUTO_KEYWORDS = True

    def second_keyword(self):
        pass
"""

needs_class_lookup = pytest.mark.skipif(
    RF_VERSION < (7, 2), reason="Robot Framework looks for a marked library class since 7.2"
)


class TestLibraryClassLikeRobot:
    """Without a class named like the module, Robot Framework 7.2 and newer load the one class of the module marked
    with ROBOT_AUTO_KEYWORDS, and the module when there is none or more than one."""

    @pytest.fixture
    def issue_lib(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        package = tmp_path / "mylib"
        package.mkdir()
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "keywords.py").write_text(ISSUE_LIB, encoding="utf-8")
        # the spawned worker takes over sys.path
        monkeypatch.syspath_prepend(str(tmp_path))
        return package / "keywords.py"

    @needs_class_lookup
    def test_class_with_another_name_than_its_module(
        self, imports_manager: ImportsManager, tmp_path: Path, issue_lib: Path
    ) -> None:
        doc: LibraryDoc = imports_manager._run_in_subprocess(
            get_library_doc,
            ("mylib.keywords", (), str(tmp_path), str(tmp_path), None, None),
            "Loading library 'mylib.keywords'",
        )

        assert not doc.errors
        assert [kw.name for kw in doc.keywords] == ["Do Greeting"]
        keyword = doc.keywords["Do Greeting"]
        assert keyword.source == str(issue_lib)
        assert keyword.line_no == ISSUE_LIB.splitlines().index("    def do_greeting(self, name: str) -> str:") + 1

    @pytest.mark.skipif(RF_VERSION >= (7, 2), reason="Robot Framework looks for a marked library class since 7.2")
    def test_module_before_robot_framework_7_2(
        self, imports_manager: ImportsManager, tmp_path: Path, issue_lib: Path
    ) -> None:
        doc: LibraryDoc = imports_manager._run_in_subprocess(
            get_library_doc,
            ("mylib.keywords", (), str(tmp_path), str(tmp_path), None, None),
            "Loading library 'mylib.keywords'",
        )

        assert not doc.keywords

    @needs_class_lookup
    def test_class_marked_with_library_by_path(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        library = tmp_path / "deco_lib.py"
        library.write_text(DECORATED_LIB, encoding="utf-8")

        doc = _load_library(imports_manager, tmp_path, library, ())

        assert not doc.errors
        assert [kw.name for kw in doc.keywords] == ["Greet"]

    def test_module_with_two_marked_classes(self, imports_manager: ImportsManager, tmp_path: Path) -> None:
        library = tmp_path / "two_marked.py"
        library.write_text(TWO_MARKED_CLASSES_LIB, encoding="utf-8")

        doc = _load_library(imports_manager, tmp_path, library, ())

        assert not doc.keywords
