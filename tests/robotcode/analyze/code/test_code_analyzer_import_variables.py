"""Tests that `robotcode analyze code` resolves the names of imports with the variables known at each import, as
Robot Framework does: in order, with the precedence of variables of the same name, and without a variable whose
value failed at an earlier import.
"""

from pathlib import Path
from typing import Dict, List

import pytest
from pytest_mock import MockerFixture

from robotcode.core.lsp.types import DiagnosticSeverity
from robotcode.robot.config.model import RobotBaseProfile
from robotcode.robot.diagnostics import library_doc

from .test_code_analyzer_python_evaluation import KEYWORDS, _problems

pytestmark = pytest.mark.usefixtures("analysis_cache_of_the_module")

NOT_FOUND = "Variable '${{{}}}' not found"
DYN = "def get_variables(x):\n    return {'FROM_ARG': x}\n"
# loads only with the value `sub`
MY_LIB = (
    "class MyLib:\n    def __init__(self, a):\n        if a != 'sub':\n            raise ValueError(a)\n\n"
    "    def my_keyword(self):\n        pass\n"
)


@pytest.fixture(params=[False, True], ids=["namespace analyzer", "semantic analyzer"])
def semantic_model(request: pytest.FixtureRequest) -> bool:
    return bool(request.param)


def test_a_variable_that_a_later_import_brings_is_not_used_before_it(semantic_model: bool, tmp_path: Path) -> None:
    messages: List[str] = []
    suite = "*** Settings ***\nResource    ${R}/k.resource\nResource    defs.resource\nResource    ${R}/k.resource\n"

    problems = _problems(
        tmp_path,
        {"suite.robot": suite, "defs.resource": "*** Variables ***\n${R}    sub\n"},
        messages=messages,
        semantic_model=semantic_model,
    )

    assert [line for line, *_ in problems] == [1]
    assert NOT_FOUND.format("R") in messages[0]


def test_a_variable_of_the_file_uses_a_variable_of_an_earlier_import(semantic_model: bool, tmp_path: Path) -> None:
    suite = (
        "*** Settings ***\nVariables    vars.py\nResource    ${DIR}/k.resource\n"
        "\n*** Variables ***\n${DIR}    ${OTHER}\n"
    )

    assert (
        _problems(tmp_path, {"suite.robot": suite, "vars.py": "OTHER = 'sub'\n"}, semantic_model=semantic_model) == []
    )


def test_of_two_variable_files_with_the_same_variable_the_first_one_counts(
    semantic_model: bool, tmp_path: Path
) -> None:
    suite = "*** Settings ***\nVariables    v1.py\nVariables    v2.py\nResource    ${X}/k.resource\n"

    assert (
        _problems(
            tmp_path,
            {"suite.robot": suite, "v1.py": "X = 'sub'\n", "v2.py": "X = 'other'\n"},
            semantic_model=semantic_model,
        )
        == []
    )


def test_a_variable_of_the_file_counts_before_one_of_a_variable_file(semantic_model: bool, tmp_path: Path) -> None:
    suite = "*** Settings ***\nVariables    v1.py\nResource    ${X}/k.resource\n\n*** Variables ***\n${X}    sub\n"

    problems = _problems(tmp_path, {"suite.robot": suite, "v1.py": "X = 'other'\n"}, semantic_model=semantic_model)

    # the own variable is reported for hiding the imported one, the import is found
    assert [line for line, *_ in problems] == [5]


def test_a_variable_whose_value_fails_is_reported_at_each_import_that_uses_it(
    semantic_model: bool, tmp_path: Path
) -> None:
    messages: List[str] = []
    suite = (
        "*** Settings ***\nResource    ${DIR}/k.resource\nVariables    vars.py\nResource    ${DIR}/l.resource\n"
        "\n*** Variables ***\n${DIR}    ${OTHER}\n"
    )

    problems = _problems(
        tmp_path,
        {"suite.robot": suite, "vars.py": "OTHER = 'sub'\n", "sub/l.resource": KEYWORDS},
        messages=messages,
        semantic_model=semantic_model,
    )

    assert [line for line, *_ in problems] == [1, 3]
    assert all(NOT_FOUND.format("DIR") in message for message in messages)


def test_the_arguments_of_an_import_whose_file_is_missing_are_not_resolved(
    semantic_model: bool, tmp_path: Path
) -> None:
    suite = (
        "*** Settings ***\nLibrary    missing.py    ${DIR}\nVariables    vars.py\nResource    ${DIR}/k.resource\n"
        "\n*** Variables ***\n${DIR}    ${OTHER}\n"
    )

    problems = _problems(tmp_path, {"suite.robot": suite, "vars.py": "OTHER = 'sub'\n"}, semantic_model=semantic_model)

    assert [line for line, *_ in problems] == [1]


def test_a_library_argument_that_uses_a_variable_whose_value_failed_is_reported(
    semantic_model: bool, tmp_path: Path
) -> None:
    messages: List[str] = []
    suite = (
        "*** Settings ***\nResource    ${DIR}/k.resource\nVariables    vars.py\nLibrary    MyLib.py    ${DIR}\n"
        "\n*** Variables ***\n${DIR}    ${OTHER}\n"
    )
    files = {"suite.robot": suite, "vars.py": "OTHER = 'sub'\n", "MyLib.py": MY_LIB}

    problems = _problems(tmp_path, files, messages=messages, semantic_model=semantic_model)

    assert [line for line, *_ in problems] == [1, 3]
    assert all(NOT_FOUND.format("DIR") in message for message in messages)


def test_a_library_argument_gets_the_value_with_precedence_of_a_name_written_otherwise(
    semantic_model: bool, tmp_path: Path
) -> None:
    suite = (
        "*** Settings ***\nResource    r.resource\nLibrary    MyLib.py    ${HOST}\n"
        "\n*** Variables ***\n${HOST}    sub\n"
    )
    files = {"suite.robot": suite, "r.resource": "*** Variables ***\n${host}    other\n", "MyLib.py": MY_LIB}

    problems = _problems(tmp_path, files, semantic_model=semantic_model)

    assert 2 not in [line for line, *_ in problems]


def test_a_file_whose_name_has_an_escaped_variable_is_imported(semantic_model: bool, tmp_path: Path) -> None:
    suite = "*** Settings ***\nLibrary    ${CURDIR}/lib\\${x}.py\n"

    problems = _problems(
        tmp_path, {"suite.robot": suite, "lib${x}.py": "def k():\n    pass\n"}, semantic_model=semantic_model
    )

    assert problems == []


def test_a_list_of_a_variable_file_in_an_import_path_is_reported_as_unknown(
    semantic_model: bool, tmp_path: Path
) -> None:
    messages: List[str] = []
    suite = "*** Settings ***\nVariables    vars.py\nResource    defs.resource\nResource    ${X}/k.resource\n"
    files = {"suite.robot": suite, "vars.py": "X = ['a']\n", "defs.resource": "*** Variables ***\n${X}    sub\n"}

    problems = _problems(tmp_path, files, messages=messages, semantic_model=semantic_model)

    assert problems == [(3, DiagnosticSeverity.WARNING, "VariableValueUnknown")]
    assert "Variable '${X}' has a value the analysis doesn't know" in messages[0]


def test_a_library_argument_with_a_list_of_a_variable_file_is_reported_as_unknown(
    semantic_model: bool, tmp_path: Path
) -> None:
    suite = "*** Settings ***\nVariables    vars.py\nLibrary    MyLib.py    ${X}\n"
    files = {"suite.robot": suite, "vars.py": "X = ['a']\n", "MyLib.py": MY_LIB}

    problems = _problems(tmp_path, files, semantic_model=semantic_model)

    assert (2, DiagnosticSeverity.WARNING, "VariableValueUnknown") in problems


def test_a_variable_file_argument_with_a_variable_that_does_not_exist_fails_the_import(
    semantic_model: bool, tmp_path: Path
) -> None:
    messages: List[str] = []
    suite = "*** Settings ***\nVariables    dyn.py    ${NOPE}\n\n*** Test Cases ***\nT\n    Log    ${FROM_ARG}\n"

    problems = _problems(
        tmp_path, {"suite.robot": suite, "dyn.py": DYN}, messages=messages, semantic_model=semantic_model
    )

    assert (1, DiagnosticSeverity.ERROR, "VariablesImportFailed") in problems
    assert "Replacing variables from setting 'Variables' failed: Variable '${NOPE}' not found." in messages
    # the variables of the file aren't imported
    assert (5, DiagnosticSeverity.ERROR, "VariableNotFound") in problems


def test_a_variable_file_argument_that_uses_a_variable_whose_value_failed_fails_the_import(
    semantic_model: bool, tmp_path: Path
) -> None:
    messages: List[str] = []
    suite = (
        "*** Settings ***\nResource    ${DIR}/k.resource\nVariables    vars.py\nVariables    dyn.py    ${DIR}\n"
        "\n*** Variables ***\n${DIR}    ${OTHER}\n"
    )
    files = {"suite.robot": suite, "vars.py": "OTHER = 'sub'\n", "dyn.py": DYN}

    problems = _problems(tmp_path, files, messages=messages, semantic_model=semantic_model)

    assert [line for line, *_ in problems] == [1, 3]
    assert all(NOT_FOUND.format("DIR") in message for message in messages)


@pytest.mark.parametrize(
    ("argument", "files", "code"),
    [
        pytest.param("${{ 'a' }}", {}, "VariableNeedsPythonEvaluation", id="python"),
        pytest.param("${X}", {"lists.py": "X = ['a']\n"}, "VariableValueUnknown", id="unknown value"),
    ],
)
def test_a_variable_file_whose_argument_the_analysis_can_not_replace_is_loaded(
    semantic_model: bool, tmp_path: Path, argument: str, files: Dict[str, str], code: str
) -> None:
    suite = (
        f"*** Settings ***\nVariables    lists.py\nVariables    dyn.py    {argument}\n"
        "\n*** Test Cases ***\nT\n    Log    ${FROM_ARG}\n"
    )

    problems = _problems(
        tmp_path,
        {"suite.robot": suite, "dyn.py": DYN, "lists.py": "", **files},
        semantic_model=semantic_model,
    )

    assert problems == [(2, DiagnosticSeverity.WARNING, code)]


@pytest.mark.parametrize("name", ["${MOD}", "${MOD}.py"], ids=["module name", "file name"])
def test_a_variable_file_on_the_python_path_is_found_by_a_name_with_a_variable(
    semantic_model: bool, tmp_path: Path, name: str
) -> None:
    suite = f"*** Settings ***\nVariables    {name}\n\n*** Test Cases ***\nT\n    Log    ${{PP_VAR}}\n"

    problems = _problems(
        tmp_path,
        {"suite.robot": suite, "libs/pyvars.py": "PP_VAR = 1\n"},
        profile=RobotBaseProfile(python_path=["libs"], variables={"MOD": "pyvars"}),
        semantic_model=semantic_model,
    )

    assert problems == []


def test_a_project_with_variables_in_its_import_paths_makes_one_store_per_file(
    semantic_model: bool, tmp_path: Path, mocker: MockerFixture
) -> None:
    spy = mocker.spy(library_doc, "_new_robot_variables")
    files = {
        "suite.robot": "*** Settings ***\nResource    ${DIR}/a.resource\n",
        "sub/a.resource": "*** Settings ***\nResource    ${CURDIR}/k.resource\nVariables    ${CURDIR}/vars.py\n",
        "sub/k.resource": "*** Settings ***\nVariables    ${CURDIR}/vars.py\n\n" + KEYWORDS,
        "sub/vars.py": "X = 1\n",
    }

    assert (
        _problems(tmp_path, files, profile=RobotBaseProfile(variables={"DIR": "sub"}), semantic_model=semantic_model)
        == []
    )

    # suite.robot, a.resource and k.resource
    assert spy.call_count == 3


def test_a_project_without_variables_in_its_import_paths_makes_no_store(
    semantic_model: bool, tmp_path: Path, mocker: MockerFixture
) -> None:
    spy = mocker.spy(library_doc, "_new_robot_variables")
    files = {"suite.robot": "*** Settings ***\nResource    sub/k.resource\n\n*** Variables ***\n${X}    1\n"}

    assert _problems(tmp_path, files, semantic_model=semantic_model) == []

    assert spy.call_count == 0
