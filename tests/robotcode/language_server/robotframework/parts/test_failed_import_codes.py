"""The codes of failed `Library`, `Resource` and `Variables` imports.

Every scenario of the `import-failure-diagnostics` spec about imports runs on both analysis paths:
the legacy path (flag off) and the SemanticModel (flag on).
"""

import itertools
import os
import time
from pathlib import Path
from typing import Any, Iterator, List, Tuple

import pytest
from pytest_mock import MockerFixture

from robotcode.core.documents_manager import DocumentsManager
from robotcode.core.lsp.types import (
    ClientCapabilities,
    Diagnostic,
    DiagnosticSeverity,
    InitializedParams,
    InitializeParamsClientInfoType,
    MarkupContent,
    Position,
    WorkspaceFolder,
)
from robotcode.core.uri import Uri
from robotcode.core.utils.dataclasses import as_dict
from robotcode.language_server.common.parts.diagnostics import DiagnosticsMode
from robotcode.language_server.robotframework.configuration import AnalysisConfig, RobotCodeConfig
from robotcode.language_server.robotframework.protocol import RobotLanguageServerProtocol
from robotcode.language_server.robotframework.server import RobotLanguageServer
from robotcode.robot.diagnostics.diagnostics_modifier import DiagnosticsModifier
from robotcode.robot.diagnostics.imports_manager import ImportsManager
from robotcode.robot.diagnostics.workspace_config import RobotConfig
from robotcode.robot.utils import RF_VERSION
from tests.robotcode.language_server.robotframework.tools import wait_until

_file_counter = itertools.count()

ARG_LIB = """\
class ArgLib:
    def __init__(self):
        pass

    def kw(self):
        pass
"""

DEP_MISSING_LIB = """\
import not_installed_dependency_of_robotcode_tests


def kw():
    pass
"""

RAISING_LIB = 'raise RuntimeError("boom at import")\n'

MY_MOD = """\
class MyLibrary:
    def kw(self):
        pass
"""

ATTR_ERR_LIB = "None.foo\n"

INIT_DATA_ERROR_LIB = """\
from robot.errors import DataError


class InitDataErrorLib:
    def __init__(self):
        raise DataError("config missing")

    def kw(self):
        pass
"""

INIT_FAIL_LIB = """\
class InitFailLib:
    def __init__(self):
        raise ValueError("init failed")

    def kw(self):
        pass
"""

# the import is on row 1 of the suite, the call on row 5
SUITE = """\
*** Settings ***
{import_line}

*** Test Cases ***
T
    {call}
"""

WITH_TASKS_RESOURCE = """\
*** Tasks ***
Some Task
    No Operation

*** Keywords ***
Task Keyword
    No Operation
"""

ONLY_TESTS_RESOURCE = """\
*** Test Cases ***
Some Test
    No Operation
"""

UNKNOWN_HEADER_RESOURCE = """\
*** Foo ***
bar

*** Keywords ***
Foo Keyword
    No Operation
"""

MID_RESOURCE = """\
*** Settings ***
Resource    withtasks.robot

*** Keywords ***
Mid Keyword
    No Operation
"""

# the import of helpers.resource is on row 1
CYCLE_RESOURCE = """\
*** Settings ***
Resource    helpers.resource

*** Test Cases ***
Some Test
    No Operation
"""


@pytest.fixture(scope="module", params=[False, True], ids=["legacy", "model"])
def protocol(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    root = tmp_path_factory.mktemp("failed_import_codes")
    # outside the workspace, so the workspace scan at startup never reads a file while it is written
    files = tmp_path_factory.mktemp("failed_import_codes_files")
    Path(files, "lib").mkdir()
    Path(files, "res").mkdir()
    Path(files, "lib", "ArgLib.py").write_text(ARG_LIB, encoding="utf-8")
    Path(files, "lib", "DepMissingLib.py").write_text(DEP_MISSING_LIB, encoding="utf-8")
    Path(files, "lib", "RaisingLib.py").write_text(RAISING_LIB, encoding="utf-8")
    Path(files, "lib", "mymod.py").write_text(MY_MOD, encoding="utf-8")
    Path(files, "lib", "AttrErrLib.py").write_text(ATTR_ERR_LIB, encoding="utf-8")
    Path(files, "lib", "flatmod.py").write_text("X = 1\n", encoding="utf-8")
    Path(files, "lib", "InitDataErrorLib.py").write_text(INIT_DATA_ERROR_LIB, encoding="utf-8")
    Path(files, "lib", "InitFailLib.py").write_text(INIT_FAIL_LIB, encoding="utf-8")
    Path(files, "res", "notres.py").write_text("x = 1\n", encoding="utf-8")
    Path(files, "res", "withtasks.robot").write_text(WITH_TASKS_RESOURCE, encoding="utf-8")
    Path(files, "res", "onlytests.robot").write_text(ONLY_TESTS_RESOURCE, encoding="utf-8")
    Path(files, "res", "unknownheader.resource").write_text(UNKNOWN_HEADER_RESOURCE, encoding="utf-8")
    Path(files, "res", "fixme.robot").write_text(WITH_TASKS_RESOURCE, encoding="utf-8")
    Path(files, "res", "mid.resource").write_text(MID_RESOURCE, encoding="utf-8")
    Path(files, "res", "cycle.resource").write_text(CYCLE_RESOURCE, encoding="utf-8")
    Path(files, "res", "helpers.resource").write_text(
        "*** Settings ***\nResource    cycle.resource\n", encoding="utf-8"
    )
    # old enough for its doc to be stored in the cache when it is analysed as a suite
    suite_first = Path(files, "res", "suitefirst.robot")
    suite_first.write_text(WITH_TASKS_RESOURCE, encoding="utf-8")
    settled = time.time() - 60
    os.utime(suite_first, (settled, settled))

    protocol = RobotLanguageServerProtocol(RobotLanguageServer())
    protocol._initialize(
        ClientCapabilities(),
        root_path=str(root),
        root_uri=root.as_uri(),
        workspace_folders=[WorkspaceFolder(name="test workspace", uri=root.as_uri())],
        client_info=InitializeParamsClientInfoType(name="TestClient", version="1.0.0"),
    )
    settings: dict[str, Any] = {
        RobotCodeConfig.__config_section__: as_dict(
            RobotCodeConfig(
                robot=RobotConfig(python_path=[str(Path(files, "lib"))]),
                analysis=AnalysisConfig(diagnostic_mode=DiagnosticsMode.OFF),
            ),
            encode=False,
        )
    }
    if request.param:
        settings[RobotCodeConfig.__config_section__]["experimental"] = {"semantic_model": True}
    protocol.workspace.settings = settings

    protocol._initialized(InitializedParams())
    assert protocol.diagnostics.workspace_analyzed_event.wait(300), "the workspace analysis did not end"
    try:
        yield protocol, files, request.param
    finally:
        protocol._shutdown()


def _file_diagnostics(protocol: Any, path: Path) -> Tuple[List[Diagnostic], Any]:
    lsp, _, semantic_model = protocol
    document = lsp.documents.get_or_open_document(path, "robotframework")
    namespace = lsp.documents_cache.get_namespace(document)
    assert (namespace.semantic_model is not None) == semantic_model
    return list(namespace.diagnostics), lsp.documents_cache.get_model(document)


def _write_suite(protocol: Any, import_line: str, call: str = "No Operation") -> Path:
    _, files, _ = protocol
    path = Path(files, f"suite_{next(_file_counter)}.robot")
    path.write_text(SUITE.format(import_line=import_line, call=call), encoding="utf-8")
    return path


def _suite_diagnostics(protocol: Any, import_line: str, call: str = "No Operation") -> Tuple[List[Diagnostic], Any]:
    return _file_diagnostics(protocol, _write_suite(protocol, import_line, call))


def _import_diagnostics(protocol: Any, import_line: str) -> Tuple[List[Diagnostic], Any]:
    diagnostics, model = _suite_diagnostics(protocol, import_line)
    return [d for d in diagnostics if d.range.start.line == 1], model


def _on_row(diagnostics: List[Diagnostic], row: int) -> List[Diagnostic]:
    return [d for d in diagnostics if d.range.start.line == row]


def _codes(diagnostics: List[Diagnostic]) -> List[Any]:
    return sorted(str(d.code) for d in diagnostics)


def _only(diagnostics: List[Diagnostic], code: str) -> Diagnostic:
    [diagnostic] = [d for d in diagnostics if d.code == code]
    assert diagnostic.severity == DiagnosticSeverity.ERROR
    return diagnostic


# --- An import whose file or module is not found ---


def test_library_that_is_not_installed(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    NoSuchLibrary")

    assert _codes(diagnostics) == ["LibraryNotFound"]
    assert _only(diagnostics, "LibraryNotFound").message.startswith(
        "Importing library 'NoSuchLibrary' failed: ModuleNotFoundError"
    )


def test_class_that_the_module_does_not_contain(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    mymod.MyLibary")

    assert _codes(diagnostics) == ["LibraryNotFound"]
    assert _only(diagnostics, "LibraryNotFound").message == (
        "Importing library 'mymod.MyLibary' failed: Module 'mymod' does not contain 'MyLibary'."
    )


@pytest.mark.parametrize(
    ("import_line", "code"),
    [
        pytest.param("Library    flatmod.sub.Thing", "LibraryNotFound", id="library"),
        pytest.param("Variables    flatmod.sub.Thing", "VariablesNotFound", id="variables"),
    ],
)
def test_name_below_a_module_that_is_not_a_package(protocol: Any, import_line: str, code: str) -> None:
    diagnostics, _ = _import_diagnostics(protocol, import_line)

    assert _codes(diagnostics) == [code]


def test_variable_file_imported_by_a_module_name_that_does_not_exist(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Variables    no_such_variables_module")

    assert _codes(diagnostics) == ["VariablesNotFound"]


@pytest.mark.parametrize(
    ("import_line", "code"),
    [
        pytest.param("Library    ${CURDIR}/lib/NoFile.py", "LibraryNotFound", id="library"),
        pytest.param("Variables    ${CURDIR}/vars/missing.py", "VariablesNotFound", id="variables"),
    ],
)
def test_path_with_a_variable(protocol: Any, import_line: str, code: str) -> None:
    diagnostics, _ = _import_diagnostics(protocol, import_line)

    assert _codes(diagnostics) == [code]


def test_library_file_that_does_not_exist(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ./lib/NoFile.py")

    assert _codes(diagnostics) == ["LibraryNotFound"]
    assert _only(diagnostics, "LibraryNotFound").message == "Test library './lib/NoFile.py' does not exist."


def test_resource_file_that_does_not_exist(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Resource    ./res/missing.resource")

    assert _codes(diagnostics) == ["ResourceNotFound"]
    assert _only(diagnostics, "ResourceNotFound").message == "Resource file './res/missing.resource' does not exist."


def test_variable_file_that_does_not_exist(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Variables    ./vars/missing.py")

    assert _codes(diagnostics) == ["VariablesNotFound"]
    assert _only(diagnostics, "VariablesNotFound").message == "Variable file './vars/missing.py' does not exist."


# --- Other failures of an import ---


def test_wrong_library_arguments(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ./lib/ArgLib.py    1")

    assert _codes(diagnostics) == ["LibraryImportFailed", "LibraryLoadedWithoutArguments"]
    assert _only(diagnostics, "LibraryImportFailed").message == "Library 'ArgLib' expected 0 arguments, got 1."


def test_wrong_arguments_for_a_library_imported_by_name(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ArgLib    1")

    assert _codes(diagnostics) == ["LibraryImportFailed", "LibraryLoadedWithoutArguments"]
    assert _only(diagnostics, "LibraryImportFailed").message == "Library 'ArgLib' expected 0 arguments, got 1."


@pytest.mark.parametrize(
    "import_line",
    [
        pytest.param("Library    InitDataErrorLib", id="by name"),
        pytest.param("Library    ./lib/InitDataErrorLib.py", id="by path"),
    ],
)
def test_init_that_raises_robot_frameworks_data_error(protocol: Any, import_line: str) -> None:
    diagnostics, _ = _import_diagnostics(protocol, import_line)

    assert _codes(diagnostics) == ["LibraryImportFailed"]
    assert _only(diagnostics, "LibraryImportFailed").message.rstrip().endswith("failed: config missing")


def test_variable_in_the_import_name_that_cannot_be_resolved(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Resource    ${NOPE}/x.resource")

    assert _codes(diagnostics) == ["ResourceImportFailed", "VariableNotFound"]
    assert _only(diagnostics, "ResourceImportFailed").message == (
        "Replacing variables from setting 'Resource' failed: Variable '${NOPE}' not found."
    )


def test_resource_file_with_an_invalid_extension(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Resource    ./res/notres.py")

    assert _codes(diagnostics) == ["ResourceImportFailed"]
    assert _only(diagnostics, "ResourceImportFailed").message.startswith("Invalid resource file extension '.py'.")


def test_variable_file_with_a_name_that_cannot_be_resolved(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Variables    ${NOPE}/v.py")

    assert _codes(diagnostics) == ["VariableNotFound", "VariablesImportFailed"]
    _only(diagnostics, "VariablesImportFailed")


# --- Errors inside the imported file keep their code ---


def test_library_with_a_missing_dependency(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ./lib/DepMissingLib.py")

    assert _codes(diagnostics) == ["ImportContainsErrors"]


def test_library_that_raises_while_it_is_imported(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ./lib/RaisingLib.py")

    assert _codes(diagnostics) == ["ImportContainsErrors"]


def test_library_that_raises_attribute_error_while_it_is_imported(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ./lib/AttrErrLib.py")

    assert _codes(diagnostics) == ["ImportContainsErrors"]


def test_init_that_raises_an_exception(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Library    ./lib/InitFailLib.py")

    assert _codes(diagnostics) == ["ImportContainsErrors"]


# --- A variable file of the configuration that doesn't exist ---


def test_missing_variable_file_in_the_configuration(tmp_path: Path, mocker: MockerFixture) -> None:
    document_cache_helper = mocker.MagicMock()
    document_cache_helper.get_languages_for_document.return_value = None
    manager = ImportsManager(
        DocumentsManager(),
        None,
        document_cache_helper,
        tmp_path,
        {},
        ["missing_vars.py"],
        None,
        [],
        [],
        [],
        [],
        tmp_path,
    )

    [diagnostic] = manager.diagnostics

    assert diagnostic.code == "VariablesNotFound"
    assert diagnostic.severity == DiagnosticSeverity.ERROR
    assert diagnostic.message.endswith("Variable file 'missing_vars.py' does not exist.")


# --- A resource file that Robot Framework refuses to import ---

needs_rf_61 = pytest.mark.skipif(RF_VERSION < (6, 1), reason="unrecognised headers fail the import from RF 6.1 on")
before_rf_61 = pytest.mark.skipif(RF_VERSION >= (6, 1), reason="unrecognised headers fail the import from RF 6.1 on")


def test_resource_file_with_a_tasks_section_and_keywords(protocol: Any) -> None:
    diagnostics, _ = _suite_diagnostics(protocol, "Resource    ./res/withtasks.robot", "Task Keyword")

    assert _codes(_on_row(diagnostics, 1)) == ["ResourceImportFailed"]
    assert _only(_on_row(diagnostics, 1), "ResourceImportFailed").message.endswith(
        "on line 1: Resource file with 'Tasks' section is invalid."
    )
    assert _codes(_on_row(diagnostics, 5)) == ["KeywordNotFound"]


def test_resource_file_with_only_test_cases(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Resource    ./res/onlytests.robot")

    assert _codes(diagnostics) == ["ResourceImportFailed"]
    assert _only(diagnostics, "ResourceImportFailed").message.endswith(
        "Resource file with 'Test Cases' section is invalid."
    )


@needs_rf_61
def test_unrecognised_section_header_from_robot_framework_61_on(protocol: Any) -> None:
    diagnostics, _ = _suite_diagnostics(protocol, "Resource    ./res/unknownheader.resource", "Foo Keyword")

    assert _codes(_on_row(diagnostics, 1)) == ["ResourceImportFailed"]
    assert "Unrecognized section header '*** Foo ***'" in _only(_on_row(diagnostics, 1), "ResourceImportFailed").message
    assert _codes(_on_row(diagnostics, 5)) == ["KeywordNotFound"]


@before_rf_61
def test_unrecognised_section_header_before_robot_framework_61(protocol: Any) -> None:
    diagnostics, _ = _suite_diagnostics(protocol, "Resource    ./res/unknownheader.resource", "Foo Keyword")

    assert _on_row(diagnostics, 1) == []
    assert _on_row(diagnostics, 5) == []


def test_the_resource_file_itself(protocol: Any) -> None:
    _, files, _ = protocol
    diagnostics, _ = _file_diagnostics(protocol, Path(files, "res", "unknownheader.resource"))

    assert not [d for d in diagnostics if d.code in ("ResourceImportFailed", "DataError")]
    assert not [d for d in diagnostics if d.message.startswith("Error in file")]


def test_resource_file_analysed_as_a_suite_first(protocol: Any) -> None:
    _, files, _ = protocol
    _file_diagnostics(protocol, Path(files, "res", "suitefirst.robot"))

    diagnostics, _ = _import_diagnostics(protocol, "Resource    ./res/suitefirst.robot")

    assert _codes(diagnostics) == ["ResourceImportFailed"]


def test_resource_file_fixed(protocol: Any) -> None:
    lsp, files, _ = protocol
    suite = lsp.documents.get_or_open_document(
        _write_suite(protocol, "Resource    ./res/fixme.robot", "Task Keyword"), "robotframework"
    )
    assert _codes(lsp.documents_cache.get_namespace(suite).diagnostics) == ["KeywordNotFound", "ResourceImportFailed"]

    resource = lsp.documents.get_or_open_document(Path(files, "res", "fixme.robot"), "robotframework")
    resource.apply_full_change((resource.version or 0) + 1, "*** Keywords ***\nTask Keyword\n    No Operation\n")
    lsp.documents.did_change(lsp, resource)

    wait_until(
        lambda: _codes(lsp.documents_cache.get_namespace(suite).diagnostics) == [],
        "the suite was not analysed again after the resource file was fixed",
        timeout=10,
    )


def test_imported_through_another_resource_file(protocol: Any) -> None:
    diagnostics, _ = _import_diagnostics(protocol, "Resource    ./res/mid.resource")

    assert _codes(diagnostics) == ["ImportContainsErrors"]


def test_going_to_the_refused_file(protocol: Any) -> None:
    lsp, files, _ = protocol
    suite = lsp.documents.get_or_open_document(
        _write_suite(protocol, "Resource    ./res/withtasks.robot"), "robotframework"
    )

    # on the file name in `Resource    ./res/withtasks.robot`
    position = Position(line=1, character=16)

    definition = lsp.robot_goto.collect_definition(lsp.robot_goto, suite, position)
    hover = lsp.robot_hover.collect(lsp.hover, suite, position)

    assert definition is not None
    assert [Uri(d.target_uri).to_path().resolve() for d in definition] == [
        Path(files, "res", "withtasks.robot").resolve()
    ]
    assert hover is not None
    assert isinstance(hover.contents, MarkupContent)
    assert hover.contents.value.startswith("### Resource *withtasks*")


def test_refused_resource_file_that_imports_itself(protocol: Any) -> None:
    _, files, _ = protocol
    diagnostics, _ = _file_diagnostics(protocol, Path(files, "res", "cycle.resource"))

    assert "ImportContainsErrors" not in _codes(_on_row(diagnostics, 1))


# --- The same codes everywhere ---


def test_suppressed(protocol: Any) -> None:
    diagnostics, model = _import_diagnostics(
        protocol, "Resource    ./res/missing.resource    # robotcode: ignore[ResourceNotFound]"
    )

    assert _codes(diagnostics) == ["ResourceNotFound"]
    assert DiagnosticsModifier(model).modify_diagnostics(diagnostics) == []
