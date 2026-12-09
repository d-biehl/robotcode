"""Tests that `robotcode analyze code` evaluates inline Python and the extended variable syntax only where the
capability `python-evaluation` is allowed: by the setting, or by an `allow` or `deny` comment where the Python
code is written.
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pytest

from robotcode.analyze.code.code_analyzer import CodeAnalyzer, DocumentDiagnosticReport
from robotcode.analyze.code.robot_framework_language_provider import RobotFrameworkLanguageProvider
from robotcode.core.lsp.types import DiagnosticSeverity
from robotcode.plugin import Application
from robotcode.robot.config.model import RobotBaseProfile
from robotcode.robot.diagnostics.workspace_config import (
    AnalysisCapabilitiesConfig,
    CapabilityLevel,
    WorkspaceAnalysisConfig,
)
from tests.robotcode.language_server.robotframework.tools import write_project

pytestmark = pytest.mark.usefixtures("analysis_cache_of_the_module")

KEYWORDS = "*** Keywords ***\nK\n    No Operation\n"
USES_K = "\n*** Test Cases ***\nT\n    K\n"

Problem = Tuple[int, Optional[DiagnosticSeverity], str]


def _problems(
    root: Path,
    files: Dict[str, str],
    python_evaluation: Optional[CapabilityLevel] = None,
    profile: Optional[RobotBaseProfile] = None,
    messages: Optional[List[str]] = None,
    semantic_model: bool = False,
) -> List[Problem]:
    """Analyze the project as `robotcode analyze code` does; the 0-based line, severity and code of each problem
    of `suite.robot`, and its messages appended to `messages`."""
    write_project(root, {"sub/k.resource": KEYWORDS, **files})
    analyzer = CodeAnalyzer(
        app=Application(),
        analysis_config=WorkspaceAnalysisConfig(
            capabilities=AnalysisCapabilitiesConfig(python_evaluation=python_evaluation), semantic_model=semantic_model
        ),
        robot_profile=profile if profile is not None else RobotBaseProfile(),
        root_folder=root,
    )
    problems: List[Problem] = []
    try:
        for report in analyzer.run():
            if isinstance(report, DocumentDiagnosticReport) and report.document.uri.to_path().name == "suite.robot":
                problems += sorted((d.range.start.line, d.severity, str(d.code)) for d in report.items)
                if messages is not None:
                    messages += [d.message for d in report.items]
    finally:
        provider = next(h for h in analyzer.language_handlers if isinstance(h, RobotFrameworkLanguageProvider))
        folder = analyzer.workspace.workspace_folders[0]
        provider.document_cache.get_imports_manager_for_workspace_folder(folder).data_cache.close()
    return problems


NEEDS_PYTHON = DiagnosticSeverity.WARNING, "VariableNeedsPythonEvaluation"


def test_unused_variables_with_python_are_not_evaluated(tmp_path: Path) -> None:
    write_project(tmp_path, {"MyLibrary.py": "class MyLibrary:\n    def my_keyword(self):\n        pass\n"})
    suite = (
        "*** Settings ***\nResource    ${DIR}/k.resource\nLibrary    ${CURDIR}/MyLibrary.py\n"
        "\n*** Variables ***\n"
        f"${{UNUSED}}     ${{{{ open(r'{tmp_path / 'inline'}', 'w').close() }}}}\n"
        f"${{UNUSED2}}    ${{EMPTY.join(open(r'{tmp_path / 'extended'}', 'w').close() or '')}}\n" + USES_K
    )

    assert _problems(tmp_path, {"suite.robot": suite}, profile=RobotBaseProfile(variables={"DIR": "sub"})) == []
    assert not (tmp_path / "inline").exists()
    assert not (tmp_path / "extended").exists()


def test_a_variable_in_an_import_path_resolves_as_before(tmp_path: Path) -> None:
    suite = "*** Settings ***\nResource    ${DIR}/k.resource\n" + USES_K

    assert _problems(tmp_path, {"suite.robot": suite}, profile=RobotBaseProfile(variables={"DIR": "sub"})) == []


def test_an_import_name_with_inline_python_is_reported(tmp_path: Path) -> None:
    messages: List[str] = []
    suite = '*** Settings ***\nResource    ${{ "sub" }}/k.resource\n'

    assert _problems(tmp_path, {"suite.robot": suite}, messages=messages) == [(1, *NEEDS_PYTHON)]
    assert "allow[python-evaluation]" in messages[0]


def test_an_import_argument_with_inline_python_is_reported(tmp_path: Path) -> None:
    library = (
        "class MyLibrary:\n    def __init__(self, a='x'):\n        pass\n\n    def my_keyword(self):\n        pass\n"
    )
    suite = (
        "*** Settings ***\nLibrary    ${CURDIR}/MyLibrary.py    ${{ 1 + 1 }}\n\n*** Test Cases ***\nT\n    My Keyword\n"
    )

    problems = _problems(tmp_path, {"MyLibrary.py": library, "suite.robot": suite})

    assert (1, *NEEDS_PYTHON) in problems
    # the library is loaded without the argument, so its keywords are known
    assert [p for p in problems if p[2] == "KeywordNotFound"] == []


@pytest.mark.parametrize(
    ("python_evaluation", "expected"),
    [
        pytest.param(CapabilityLevel.ALLOW, [], id="allow"),
        pytest.param(CapabilityLevel.DENY, [(1, *NEEDS_PYTHON), (5, DiagnosticSeverity.ERROR, "KeywordNotFound")]),
    ],
)
def test_the_setting_allows_or_denies(
    tmp_path: Path, python_evaluation: CapabilityLevel, expected: List[Problem]
) -> None:
    suite = '*** Settings ***\nResource    ${{ "sub" }}/k.resource\n' + USES_K

    assert _problems(tmp_path, {"suite.robot": suite}, python_evaluation) == expected


def test_a_comment_at_an_import_allows_it(tmp_path: Path) -> None:
    suite = '*** Settings ***\nResource    ${{ "sub" }}/k.resource    # robotcode: allow[python-evaluation]\n' + USES_K

    assert _problems(tmp_path, {"suite.robot": suite}) == []


def test_a_comment_at_a_definition_allows_its_value(tmp_path: Path) -> None:
    files = {
        "vars.resource": '*** Variables ***\n${DIR}    ${{ "sub" }}    # robotcode: allow[python-evaluation]\n',
        "suite.robot": "*** Settings ***\nResource    vars.resource\nResource    ${DIR}/k.resource\n" + USES_K,
    }

    assert _problems(tmp_path, files) == []


def test_a_comment_in_the_first_column_denies_for_the_rest_of_the_file(tmp_path: Path) -> None:
    suite = '# robotcode: deny[python-evaluation]\n*** Settings ***\nResource    ${{ "sub" }}/k.resource\n' + USES_K

    assert (2, *NEEDS_PYTHON) in _problems(tmp_path, {"suite.robot": suite}, CapabilityLevel.ALLOW)


def test_a_name_that_is_not_a_capability_gets_a_hint(tmp_path: Path) -> None:
    messages: List[str] = []
    suite = "# robotcode: allow[KeywordNotFound]\n*** Test Cases ***\nT\n    No Operation\n"

    assert _problems(tmp_path, {"suite.robot": suite}, messages=messages) == [
        (0, DiagnosticSeverity.HINT, "UnknownCapability")
    ]
    assert "'KeywordNotFound' is not a capability" in messages[0]


def test_an_import_of_a_file_whose_import_needs_python_is_a_warning(tmp_path: Path) -> None:
    files = {
        "common.resource": '*** Settings ***\nResource    ${{ "sub" }}/k.resource\n',
        "suite.robot": "*** Settings ***\nResource    common.resource\n",
    }

    assert _problems(tmp_path, files) == [(1, DiagnosticSeverity.WARNING, "ImportContainsErrors")]


def test_a_comment_on_a_continuation_line_of_an_import_allows_it(tmp_path: Path) -> None:
    suite = (
        '*** Settings ***\nResource\n...    ${{ "sub" }}/k.resource    # robotcode: allow[python-evaluation]\n' + USES_K
    )

    assert _problems(tmp_path, {"suite.robot": suite}) == []


def test_a_comment_on_a_continuation_line_of_a_definition_allows_its_value(tmp_path: Path) -> None:
    files = {
        "vars.resource": '*** Variables ***\n${DIR}\n...    ${{ "sub" }}    # robotcode: allow[python-evaluation]\n',
        "suite.robot": "*** Settings ***\nResource    vars.resource\nResource    ${DIR}/k.resource\n" + USES_K,
    }

    assert _problems(tmp_path, files) == []


def test_arguments_of_a_configured_variable_file_resolve_as_before(tmp_path: Path) -> None:
    write_project(tmp_path, {"vars.py": "def get_variables(value):\n    return {'FROM_FILE': value}\n"})
    # the resource is found only when the argument is evaluated to `sub`
    suite = "*** Settings ***\nResource    ${FROM_FILE}/k.resource\n" + USES_K
    profile = RobotBaseProfile(variable_files=[f"{tmp_path / 'vars.py'}:${{{{ 'sub' }}}}"])

    assert _problems(tmp_path, {"suite.robot": suite}, profile=profile) == []


ALLOW_COMMENT = "    # robotcode: allow[python-evaluation]"
LIBRARY_WITH_ARGUMENT = (
    "class MyLibrary:\n    def __init__(self, a='x'):\n        pass\n\n    def my_keyword(self):\n        pass\n"
)


@pytest.mark.parametrize(
    ("first_line", "argument_line", "expected"),
    [
        pytest.param(ALLOW_COMMENT, "", [(1, *NEEDS_PYTHON)], id="comment-on-the-first-line"),
        pytest.param("", ALLOW_COMMENT, [], id="comment-on-the-argument-line"),
    ],
)
def test_a_comment_decides_for_an_argument_on_its_line_only(
    tmp_path: Path, first_line: str, argument_line: str, expected: List[Problem]
) -> None:
    suite = (
        f"*** Settings ***\nLibrary    ${{CURDIR}}/MyLibrary.py{first_line}\n...    ${{{{ 1 + 1 }}}}{argument_line}\n"
        "\n*** Test Cases ***\nT\n    My Keyword\n"
    )

    problems = _problems(tmp_path, {"MyLibrary.py": LIBRARY_WITH_ARGUMENT, "suite.robot": suite})

    assert [p for p in problems if p[2] != "LibraryLoadedWithoutArguments"] == expected


def test_a_comment_on_the_line_of_a_name_does_not_allow_a_value_on_the_next_line(tmp_path: Path) -> None:
    messages: List[str] = []
    files = {
        "vars.resource": '*** Variables ***\n${DIR}    # robotcode: allow[python-evaluation]\n...    ${{ "sub" }}\n',
        "suite.robot": "*** Settings ***\nResource    vars.resource\nResource    ${DIR}/k.resource\n" + USES_K,
    }

    assert (2, *NEEDS_PYTHON) in _problems(tmp_path, files, messages=messages)
    # the message names the line of the value, where the comment belongs
    assert "vars.resource:3)" in messages[0]
