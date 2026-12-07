"""Tests that the variables of an import resolution grow with each import, as Robot Framework keeps them.

Each import adds the variables it brings without replacing one that is there, and a name or an argument resolves
only the variables it uses. A marker file in `tmp_path` shows whether a piece of Python ran.
"""

from pathlib import Path
from typing import Any

import pytest
from robot.errors import DataError

from robotcode.robot.diagnostics.entities import DefinedValue, NativeValue, PythonEvaluation
from robotcode.robot.diagnostics.library_doc import (
    ImportVariables,
    VariableNeedsPythonEvaluation,
    VariableValueUnknown,
)

from .test_python_evaluation import reads_variables_in_inline_python

DENIED = PythonEvaluation(allowed=False, setting=False)
ALLOWED = PythonEvaluation(allowed=True, setting=True)


@pytest.fixture(autouse=True)
def _working_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # resolving changes into the working directory of the store; the test's directory is restored afterwards
    monkeypatch.chdir(tmp_path)


def _defined(root: Path, name: str, value: str) -> DefinedValue:
    return DefinedValue(name, (value,), str(root / "vars.resource"), 1, (None,), (1,))


def _variables(root: Path, python_evaluation: PythonEvaluation = DENIED, **command_line: Any) -> ImportVariables:
    return ImportVariables(str(root), {f"${{{k}}}": v for k, v in command_line.items()}, python_evaluation)


def _name(variables: ImportVariables, root: Path, name: str, python_evaluation: PythonEvaluation = DENIED) -> str:
    return variables.replace_import_name(name, "Resource", str(root), python_evaluation)


def _not_found(name: str) -> str:
    return rf"Replacing variables from setting 'Resource' failed: Variable '\$\{{{name}\}}' not found"


def test_a_name_resolves_with_a_variable_added_before_it_and_not_with_one_added_after_it(tmp_path: Path) -> None:
    variables = _variables(tmp_path)

    with pytest.raises(DataError, match=_not_found("DIR")):
        _name(variables, tmp_path, "${DIR}/k.resource")

    variables.add([("${DIR}", _defined(tmp_path, "${DIR}", "sub"))])

    assert _name(variables, tmp_path, "${DIR}/k.resource") == "sub/k.resource"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        pytest.param(("${X}", "defined"), ("${X}", "defined"), id="two definitions"),
        pytest.param(("${X}", "defined"), ("${X}", "native"), id="a definition and a value of a variable file"),
        pytest.param(("${X}", "native"), ("${X}", "defined"), id="a value of a variable file and a definition"),
        pytest.param(("${X}", "defined"), ("${x}", "defined"), id="a name written otherwise"),
    ],
)
def test_of_two_added_values_of_a_name_the_first_one_counts(tmp_path: Path, first: Any, second: Any) -> None:
    variables = _variables(tmp_path)

    for (name, kind), value in ((first, "first"), (second, "second")):
        variables.add([(name, _defined(tmp_path, name, value) if kind == "defined" else NativeValue(value))])

    assert _name(variables, tmp_path, "${X}") == "first"


def test_a_command_line_variable_counts_before_an_added_one(tmp_path: Path) -> None:
    variables = _variables(tmp_path, X="command line")

    variables.add([("${X}", _defined(tmp_path, "${X}", "added"))])

    assert _name(variables, tmp_path, "${X}") == "command line"


def test_a_variable_whose_value_the_analysis_does_not_know_is_reported_and_keeps_a_later_one_out(
    tmp_path: Path,
) -> None:
    variables = _variables(tmp_path)

    # a variable file's list or object, which the analysis has no value of
    variables.add([("${X}", None)])
    variables.add([("${X}", _defined(tmp_path, "${X}", "later"))])

    with pytest.raises(VariableValueUnknown, match=r"Variable '\$\{X\}' has a value the analysis doesn't know"):
        _name(variables, tmp_path, "${X}")


def test_a_value_that_uses_a_value_the_analysis_does_not_know_is_reported(tmp_path: Path) -> None:
    variables = _variables(tmp_path)
    variables.add([("${X}", None)])
    variables.add([("${Y}", _defined(tmp_path, "${Y}", "${X}/sub"))])

    for _ in range(2):
        with pytest.raises(VariableValueUnknown, match=r"'\$\{X\}'"):
            _name(variables, tmp_path, "${Y}")


def test_the_variables_for_a_loading_process_are_those_of_the_store(tmp_path: Path) -> None:
    variables = _variables(tmp_path)
    assert variables.as_dict() is None

    variables.add([("${DIR}", _defined(tmp_path, "${DIR}", "${OTHER}")), ("${A}", _defined(tmp_path, "${A}", "a"))])
    variables.add([("${X}", None), ("${a}", NativeValue("other"))])
    with pytest.raises(DataError):
        _name(variables, tmp_path, "${DIR}")
    _name(variables, tmp_path, "${A}")

    result = variables.as_dict()
    assert result is not None
    # the failed one is gone, a resolved one has its value, an unknown one none
    assert "${DIR}" not in result
    assert result["${A}"].value == "a"
    assert result["${X}"] is None


def test_a_delayed_value_that_fails_is_unknown_to_later_resolutions(tmp_path: Path) -> None:
    variables = _variables(tmp_path)
    variables.add([("${DIR}", _defined(tmp_path, "${DIR}", "${OTHER}"))])

    with pytest.raises(DataError, match=_not_found("DIR")):
        _name(variables, tmp_path, "${DIR}/a.resource")

    variables.add([("${OTHER}", _defined(tmp_path, "${OTHER}", "sub"))])

    assert _name(variables, tmp_path, "${OTHER}") == "sub"
    with pytest.raises(DataError, match=_not_found("DIR")):
        _name(variables, tmp_path, "${DIR}/b.resource")


def test_a_value_that_needs_python_is_reported_at_each_use(tmp_path: Path) -> None:
    variables = _variables(tmp_path)
    variables.add([("${D}", _defined(tmp_path, "${D}", f"${{{{ open(r'{tmp_path / 'value'}', 'w').close() }}}}"))])

    for _ in range(2):
        with pytest.raises(VariableNeedsPythonEvaluation, match=r"'\$\{D\}'"):
            _name(variables, tmp_path, "${D}/k.resource", ALLOWED)

    assert not (tmp_path / "value").exists()


def test_a_name_resolves_only_the_variables_it_uses(tmp_path: Path) -> None:
    variables = _variables(tmp_path, ALLOWED)
    variables.add(
        [
            ("${UNUSED}", _defined(tmp_path, "${UNUSED}", f"${{{{ open(r'{tmp_path / 'unused'}', 'w').close() }}}}")),
            ("${DIR}", _defined(tmp_path, "${DIR}", "sub")),
        ]
    )

    assert _name(variables, tmp_path, "${DIR}/k.resource", ALLOWED) == "sub/k.resource"
    assert not (tmp_path / "unused").exists()


def test_curdir_is_the_directory_of_each_import(tmp_path: Path) -> None:
    variables = _variables(tmp_path)

    assert _name(variables, tmp_path / "a", "${CURDIR}") == str(tmp_path / "a")
    assert _name(variables, tmp_path / "b", "${CURDIR}") == str(tmp_path / "b")


def test_an_argument_that_can_not_be_replaced_stays_as_written(tmp_path: Path) -> None:
    variables = _variables(tmp_path)
    variables.add([("${DIR}", _defined(tmp_path, "${DIR}", "sub"))])

    assert variables.replace_args(("${DIR}", "${MISSING}", 1), str(tmp_path), DENIED) == ("sub", "${MISSING}", 1)


@reads_variables_in_inline_python
def test_a_value_of_a_command_line_variable_file_keeps_its_type(tmp_path: Path) -> None:
    variables = _variables(tmp_path, ALLOWED, PORT=NativeValue(8270))

    assert _name(variables, tmp_path, "${{ $PORT + 1 }}", ALLOWED) == "8271"
