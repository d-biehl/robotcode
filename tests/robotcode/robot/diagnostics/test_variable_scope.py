"""Tests that the variables of a scope resolve with the precedence Robot Framework gives them."""

from pathlib import Path

import pytest

from robotcode.robot.diagnostics.entities import VariableDefinition
from robotcode.robot.diagnostics.library_doc import resolve_variable
from robotcode.robot.diagnostics.variable_scope import VariableScope


def _defined(name: str, value: str) -> VariableDefinition:
    return VariableDefinition(
        line_no=1,
        col_offset=0,
        end_line_no=1,
        end_col_offset=0,
        source="vars.resource",
        name=name,
        name_token=None,
        has_value=True,
        value=(value,),
    )


@pytest.mark.parametrize("imported_name", ["${HOST}", "${host}"])
def test_the_own_variable_counts_before_an_imported_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, imported_name: str
) -> None:
    monkeypatch.chdir(tmp_path)
    scope = VariableScope(own=[_defined("${HOST}", "own")], imported=[_defined(imported_name, "imported")])

    assert resolve_variable("${HOST}", str(tmp_path), str(tmp_path), None, scope.as_robot_variables()) == "own"
