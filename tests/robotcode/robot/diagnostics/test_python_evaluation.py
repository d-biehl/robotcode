"""Tests that resolving variables for the analysis evaluates inline Python and the extended variable syntax only
where it is allowed.

The permission at the place of what is resolved, and the permission of each value's definition, decide. A marker
file in `tmp_path` shows whether a piece of Python ran.
"""

from pathlib import Path
from typing import Any, Dict, Optional

import pytest
from robot.errors import DataError
from robot.variables import Variables

from robotcode.robot.diagnostics.entities import DefinedValue, PythonEvaluation
from robotcode.robot.diagnostics.library_doc import (
    VariableNeedsPythonEvaluation,
    find_file,
    get_library_doc,
    get_variables_doc,
    python_evaluation_for,
    resolve_args,
    resolve_variable,
)

DENIED = PythonEvaluation(allowed=False, setting=False)
ALLOWED = PythonEvaluation(allowed=True, setting=True)


def _reads_variables_in_inline_python() -> bool:
    """Whether this Robot Framework evaluates `$name` in inline Python on this Python; Robot Framework 5.0 can't on
    Python 3.14, a combination it doesn't support."""
    variables = Variables()
    variables["${D}"] = "x"
    try:
        return bool(variables.replace_string("${{ $D }}") == "x")
    except DataError:
        return False


reads_variables_in_inline_python = pytest.mark.skipif(
    not _reads_variables_in_inline_python(), reason="this Robot Framework can't evaluate `$name` on this Python"
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "k.resource").write_text("*** Keywords ***\nK\n    No Operation\n", encoding="utf-8")
    return tmp_path


def _defined(root: Path, name: str, value: str, allowed: Optional[bool] = None, line: int = 1) -> DefinedValue:
    return DefinedValue(name, (value,), str(root / "vars.resource"), line, (allowed,), (line,))


def _writes(marker: Path) -> str:
    return f"open(r'{marker}', 'w').close()"


def _unused(root: Path) -> Dict[str, Optional[Any]]:
    return {
        "${UNUSED}": _defined(root, "${UNUSED}", f"${{{{ {_writes(root / 'inline')} }}}}"),
        "${UNUSED2}": _defined(root, "${UNUSED2}", f"${{EMPTY.join({_writes(root / 'extended')} or '')}}"),
        "${DIR}": _defined(root, "${DIR}", "sub"),
    }


def _find(root: Path, name: str, variables: Dict[str, Optional[Any]], python_evaluation: PythonEvaluation) -> str:
    return find_file(name, str(root), str(root), None, variables, python_evaluation=python_evaluation)


def test_unused_variables_with_python_are_not_evaluated(root: Path) -> None:
    assert _find(root, "${DIR}/k.resource", _unused(root), DENIED) == str(root / "sub" / "k.resource")

    assert not (root / "inline").exists()
    assert not (root / "extended").exists()


def test_unused_variables_with_python_are_evaluated_where_allowed(root: Path) -> None:
    _find(root, "${DIR}/k.resource", _unused(root), ALLOWED)

    assert (root / "inline").exists()
    assert (root / "extended").exists()


def test_plain_variables_numbers_empty_and_environment_variables_resolve(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RC_PYTHON_EVALUATION", "env")

    args = resolve_args(
        ("${DIR}", "${1}", "${EMPTY}x", "%{RC_PYTHON_EVALUATION}"), str(root), str(root), None, _unused(root), DENIED
    )

    assert args == ("sub", "1", "x", "env")


@pytest.mark.parametrize("name", ["${{ 'sub' }}/k.resource", "${DIR.lower()}/k.resource"])
def test_a_name_that_needs_python_is_reported(root: Path, name: str) -> None:
    with pytest.raises(VariableNeedsPythonEvaluation, match=r"allow\[python-evaluation\]"):
        _find(root, name, _unused(root), DENIED)


@pytest.mark.parametrize("name", ["${{ 'sub' }}/k.resource", "${DIR.lower()}/k.resource"])
def test_a_name_that_needs_python_resolves_where_allowed(root: Path, name: str) -> None:
    assert _find(root, name, _unused(root), ALLOWED) == str(root / "sub" / "k.resource")


def test_a_typo_in_an_extended_name_keeps_the_not_found_message(root: Path) -> None:
    with pytest.raises(DataError, match="not found") as error:
        _find(root, "${NOPE.lower()}/k.resource", _unused(root), DENIED)

    assert not isinstance(error.value, VariableNeedsPythonEvaluation)


def test_a_value_allowed_at_its_definition_is_evaluated_where_the_place_is_denied(root: Path) -> None:
    variables: Dict[str, Optional[Any]] = {"${D}": _defined(root, "${D}", "${{ 'sub' }}", allowed=True)}

    assert _find(root, "${D}/k.resource", variables, DENIED) == str(root / "sub" / "k.resource")


def test_a_value_denied_at_its_definition_is_not_evaluated_where_the_place_is_allowed(root: Path) -> None:
    value = f"${{{{ {_writes(root / 'value')} or 'sub' }}}}"
    variables: Dict[str, Optional[Any]] = {"${D}": _defined(root, "${D}", value, line=7)}

    with pytest.raises(VariableNeedsPythonEvaluation) as error:
        _find(root, "${D}/k.resource", variables, PythonEvaluation(allowed=True, setting=False))

    assert not (root / "value").exists()
    # the comment that allows it belongs to the definition, so the message names its place
    assert f"'${{D}}' ({root / 'vars.resource'}:7)" in str(error.value)


def test_a_value_that_uses_a_denied_value_names_the_denied_definition(root: Path) -> None:
    variables: Dict[str, Optional[Any]] = {
        "${INNER}": _defined(root, "${INNER}", "${{ 'sub' }}", line=3),
        "${OUTER}": _defined(root, "${OUTER}", "${INNER}", allowed=True, line=4),
    }

    with pytest.raises(VariableNeedsPythonEvaluation, match=r"'\$\{INNER\}' \(.*:3\)"):
        _find(root, "${OUTER}/k.resource", variables, DENIED)


def test_a_variable_whose_value_needs_python_has_no_value(root: Path) -> None:
    variables: Dict[str, Optional[Any]] = {"${X}": _defined(root, "${X}", "${{ 1 + 1 }}")}

    with pytest.raises(VariableNeedsPythonEvaluation):
        resolve_variable("${X}", str(root), str(root), None, variables, DENIED)

    assert resolve_variable("${X}", str(root), str(root), None, variables, ALLOWED) == 2


def test_a_library_argument_that_needs_python_is_reported_and_the_library_loads_without_it(root: Path) -> None:
    (root / "MyLibrary.py").write_text(
        "class MyLibrary:\n    def __init__(self, a='x'):\n        pass\n\n    def my_keyword(self):\n        pass\n",
        encoding="utf-8",
    )

    doc = get_library_doc(
        str(root / "MyLibrary.py"), ("${{ 1 + 1 }}",), str(root), str(root), None, {}, python_evaluation=DENIED
    )

    assert [e.type_name for e in doc.errors or []] == ["VariableNeedsPythonEvaluation"]
    assert doc.loaded_without_arguments
    assert [k.name for k in doc.keywords] == ["My Keyword"]


def test_a_variable_file_argument_that_needs_python_is_reported_and_passed_as_written(root: Path) -> None:
    (root / "vars.py").write_text("def get_variables(a):\n    return {'A': a}\n", encoding="utf-8")

    doc = get_variables_doc(
        str(root / "vars.py"), ("${{ 1 + 1 }}",), str(root), str(root), None, {}, python_evaluation=DENIED
    )

    assert [e.type_name for e in doc.errors or []] == ["VariableNeedsPythonEvaluation"]
    assert [v.value.value for v in doc.variables if v.value is not None] == ["${{ 1 + 1 }}"]


@reads_variables_in_inline_python
def test_inline_python_that_reads_a_denied_value_is_denied(root: Path) -> None:
    variables: Dict[str, Optional[Any]] = {"${D}": _defined(root, "${D}", "${{ 'sub' }}", line=5)}

    # `$D` reads the store directly, past the finders
    with pytest.raises(VariableNeedsPythonEvaluation, match=r"'\$\{D\}' \(.*:5\)"):
        _find(root, "${{ $D + '/k.resource' }}", variables, PythonEvaluation(allowed=True, setting=False))


@reads_variables_in_inline_python
def test_a_value_that_reads_a_denied_value_has_no_value(root: Path) -> None:
    variables: Dict[str, Optional[Any]] = {
        "${D}": _defined(root, "${D}", "${{ 'sub' }}"),
        "${X}": _defined(root, "${X}", "${{ $D }}", allowed=True),
    }

    with pytest.raises(VariableNeedsPythonEvaluation):
        resolve_variable("${X}", str(root), str(root), None, variables, DENIED)


def test_each_line_of_a_value_decides_for_itself(root: Path) -> None:
    # the value continues on line 8, where a comment allows its Python; line 7 has none
    variables: Dict[str, Optional[Any]] = {
        "${D}": DefinedValue("${D}", ("${{ 'a' }}", "${{ 'b' }}"), str(root / "vars.resource"), 7, (None, True), (7, 8))
    }

    with pytest.raises(VariableNeedsPythonEvaluation, match=r"vars\.resource:7\).*'\$\{\{ 'a' \}\}'"):
        resolve_variable("${D}", str(root), str(root), None, variables, DENIED)

    variables["${D}"] = DefinedValue(
        "${D}", ("${{ 'a' }}", "${{ 'b' }}"), str(root / "vars.resource"), 7, (True, True), (7, 8)
    )
    assert resolve_variable("${D}", str(root), str(root), None, variables, DENIED) == "a b"


def test_each_argument_decides_for_itself(root: Path) -> None:
    python_evaluation = python_evaluation_for(DENIED, [("${{ 1 }}", True), ("${{ 2 }}", None)])

    args = resolve_args(("${{ 1 }}", "${{ 2 }}"), str(root), str(root), None, {}, python_evaluation)

    assert args == ("1", "${{ 2 }}")
