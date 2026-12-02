"""Tests for the capability `python-evaluation` in the language server: the editor setting overrides the entry of
`robot.toml`, and the hover shows no value for a variable whose value needs Python where it isn't allowed.

Each test runs its own language server session on a project in `tmp_path`.
"""

from pathlib import Path
from typing import List, Optional

import pytest

from robotcode.core.lsp.types import CompletionList, MarkupContent, Position, Range
from robotcode.language_server.common.parts.diagnostics import DiagnosticsMode
from robotcode.language_server.robotframework.configuration import AnalysisConfig
from robotcode.robot.diagnostics.workspace_config import (
    AnalysisCapabilitiesConfig,
    CapabilityLevel,
    WorkspaceAnalysisConfig,
)
from tests.robotcode.language_server.robotframework.tools import language_server, write_project

ALLOWED_IN_ROBOT_TOML = WorkspaceAnalysisConfig(
    capabilities=AnalysisCapabilitiesConfig(python_evaluation=CapabilityLevel.ALLOW)
)


def _editor(python_evaluation: Optional[CapabilityLevel]) -> AnalysisConfig:
    return AnalysisConfig(
        diagnostic_mode=DiagnosticsMode.OFF,
        capabilities=AnalysisCapabilitiesConfig(python_evaluation=python_evaluation),
    )


@pytest.mark.parametrize(
    ("editor", "expected"),
    [
        pytest.param(CapabilityLevel.DENY, ["VariableNeedsPythonEvaluation"], id="editor-deny"),
        pytest.param(None, [], id="editor-unset"),
    ],
)
def test_the_editor_setting_overrides_robot_toml(
    tmp_path: Path, editor: Optional[CapabilityLevel], expected: List[str]
) -> None:
    project = write_project(
        tmp_path,
        {
            "sub/k.resource": "*** Keywords ***\nK\n    No Operation\n",
            "suite.robot": '*** Settings ***\nResource    ${{ "sub" }}/k.resource\n',
        },
    )

    with language_server(project, _editor(editor), robot_toml_analysis=ALLOWED_IN_ROBOT_TOML) as protocol:
        document = protocol.documents.get_or_open_document(project / "suite.robot")
        namespace = protocol.documents_cache.get_namespace(document)

        assert [str(d.code) for d in namespace.diagnostics if d.code == "VariableNeedsPythonEvaluation"] == expected


@pytest.mark.parametrize(
    ("editor", "comment", "value"),
    [
        pytest.param(None, "", None, id="denied"),
        pytest.param(CapabilityLevel.ALLOW, "", "value: int = 2", id="allowed"),
        pytest.param(None, "    # robotcode: allow[python-evaluation]", "value: int = 2", id="allowed-at-definition"),
    ],
)
def test_the_hover_shows_no_value_where_python_is_not_evaluated(
    tmp_path: Path, editor: Optional[CapabilityLevel], comment: str, value: Optional[str]
) -> None:
    project = write_project(
        tmp_path,
        {
            "suite.robot": f"*** Variables ***\n${{X}}    ${{{{ 1 + 1 }}}}{comment}\n\n"
            "*** Test Cases ***\nT\n    Log    ${X}\n"
        },
    )

    with language_server(project, _editor(editor)) as protocol:
        document = protocol.documents.get_or_open_document(project / "suite.robot")
        hover = protocol.robot_hover.collect(protocol.hover, document, Position(line=5, character=13))

        assert hover is not None
        assert isinstance(hover.contents, MarkupContent)
        values = [line for line in hover.contents.value.splitlines() if line.startswith("value:")]
        assert values == ([value] if value is not None else [])


@pytest.mark.parametrize(
    ("comment", "completes"),
    [
        pytest.param("", False, id="denied"),
        pytest.param("    # robotcode: allow[python-evaluation]", True, id="allowed"),
    ],
)
def test_import_completion_follows_the_comment_on_its_line(tmp_path: Path, comment: str, completes: bool) -> None:
    line = 'Resource    ./${{ "sub" }}/'
    project = write_project(
        tmp_path,
        {
            "sub/k.resource": "*** Keywords ***\nK\n    No Operation\n",
            "suite.robot": f"*** Settings ***\n{line}{comment}\n",
        },
    )

    with language_server(project, _editor(None)) as protocol:
        document = protocol.documents.get_or_open_document(project / "suite.robot")
        result = protocol.robot_completion.collect(
            protocol.completion, document, Position(line=1, character=len(line)), None
        )

        items = result.items if isinstance(result, CompletionList) else result or []
        assert ("k.resource" in [item.label for item in items]) == completes


def test_the_documentation_viewer_gets_a_denied_name_as_text(tmp_path: Path) -> None:
    project = write_project(
        tmp_path,
        {
            "sub/k.resource": "*** Keywords ***\nK\n    No Operation\n",
            "suite.robot": '*** Settings ***\nResource    ${{ "sub" }}/k.resource\n',
        },
    )

    with language_server(project, _editor(None)) as protocol:
        document = protocol.documents.get_or_open_document(project / "suite.robot")
        target = protocol.robot_code_action_documentation.target_at(
            document, Range(start=Position(line=1, character=14), end=Position(line=1, character=14))
        )

        # `robotcode doc` doesn't resolve an escaped name, so it doesn't evaluate it either
        assert target is not None
        assert target.name == '\\${{ "sub" }}/k.resource'
