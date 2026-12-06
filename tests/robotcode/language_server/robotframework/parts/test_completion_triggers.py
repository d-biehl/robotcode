"""When typed spaces and tabs open the completion list by themselves.

Every scenario of the `completion-triggers` spec: a request is triggered by the typed
character, asked for with Ctrl+Space, or asked for by typing a letter (`INVOKED`).
"""

from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple

import pytest

from robotcode.core.lsp.types import (
    ClientCapabilities,
    CompletionContext,
    CompletionList,
    CompletionTriggerKind,
    InitializedParams,
    InitializeParamsClientInfoType,
    Position,
    SignatureHelpContext,
    SignatureHelpTriggerKind,
    WorkspaceFolder,
)
from robotcode.core.text_document import TextDocument
from robotcode.core.utils.dataclasses import as_dict
from robotcode.language_server.common.parts.diagnostics import DiagnosticsMode
from robotcode.language_server.robotframework.configuration import AnalysisConfig, CompletionConfig, RobotCodeConfig
from robotcode.language_server.robotframework.protocol import RobotLanguageServerProtocol
from robotcode.language_server.robotframework.server import RobotLanguageServer

# the rows and the columns of the cursor are in the comments of the tests
SUITE = (
    "*** Settings ***\n"
    "Library    Collections\n"
    "\n"
    "*** Test Cases ***\n"
    "T\n"
    "    \n"
    "    Log    \n"
    "    ${x}=    \n"
    "    Should Be \n"
    "    L\n"
    "\t\n"
    "    FOR    ${i}    IN    a    b\n"
    "        \n"
    "    END\n"
)


def _both_off() -> CompletionConfig:
    return CompletionConfig(suggest_on_indentation=False, suggest_on_separator=False)


@pytest.fixture(scope="module")
def protocol(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Tuple[RobotLanguageServerProtocol, TextDocument]]:
    root = tmp_path_factory.mktemp("completion_triggers")
    files = tmp_path_factory.mktemp("completion_triggers_files")
    suite = Path(files, "suite.robot")
    suite.write_text(SUITE, encoding="utf-8")

    lsp = RobotLanguageServerProtocol(RobotLanguageServer())
    lsp._initialize(
        ClientCapabilities(),
        root_path=str(root),
        root_uri=root.as_uri(),
        workspace_folders=[WorkspaceFolder(name="test workspace", uri=root.as_uri())],
        client_info=InitializeParamsClientInfoType(name="TestClient", version="1.0.0"),
    )
    lsp.workspace.settings = {
        RobotCodeConfig.__config_section__: as_dict(
            RobotCodeConfig(analysis=AnalysisConfig(diagnostic_mode=DiagnosticsMode.OFF)), encode=False
        )
    }
    lsp._initialized(InitializedParams())
    assert lsp.diagnostics.workspace_analyzed_event.wait(300), "the workspace analysis did not end"
    try:
        yield lsp, lsp.documents.get_or_open_document(suite, "robotframework")
    finally:
        lsp._shutdown()


def _typed(character: str) -> CompletionContext:
    return CompletionContext(trigger_kind=CompletionTriggerKind.TRIGGER_CHARACTER, trigger_character=character)


ASKED = CompletionContext(trigger_kind=CompletionTriggerKind.INVOKED)


def _labels(
    protocol: Tuple[RobotLanguageServerProtocol, TextDocument],
    monkeypatch: pytest.MonkeyPatch,
    line: int,
    character: int,
    context: CompletionContext,
    config: Optional[CompletionConfig] = None,
) -> List[str]:
    lsp, document = protocol
    if config is not None:
        monkeypatch.setattr(lsp.robot_completion, "get_config", lambda document: config)
    result = lsp.robot_completion.collect(
        lsp.robot_completion, document, Position(line=line, character=character), context
    )
    items = result.items if isinstance(result, CompletionList) else result
    return [item.label for item in items or []]


# --- Indenting doesn't open the completion list ---


def test_indenting_a_step(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "    " in the test case
    assert _labels(protocol, monkeypatch, 5, 4, _typed(" ")) == []


def test_indenting_inside_a_for_loop(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "        " in the FOR loop
    assert _labels(protocol, monkeypatch, 12, 8, _typed(" ")) == []


def test_indenting_with_a_tab(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "\t" in the test case
    assert _labels(protocol, monkeypatch, 10, 1, _typed("\t")) == []


def test_suggesting_on_indentation_switched_on(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    labels = _labels(protocol, monkeypatch, 5, 4, _typed(" "), CompletionConfig(suggest_on_indentation=True))

    assert {"FOR", "IF"} <= set(labels)


# --- Completion on request at an indented line ---


def test_ctrl_space_after_the_indentation(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    assert "FOR" in _labels(protocol, monkeypatch, 5, 4, ASKED)


def test_typing_a_letter_after_the_indentation(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "    L"
    assert "Log" in _labels(protocol, monkeypatch, 9, 5, ASKED)


# --- A separator after content opens the completion list ---


def test_before_an_argument(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "    Log    "
    assert "level=" in _labels(protocol, monkeypatch, 6, 11, _typed(" "))


def test_after_an_assignment(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "    ${x}=    "
    assert "Log" in _labels(protocol, monkeypatch, 7, 13, _typed(" "))


def test_after_a_setting(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "Library    " before "Collections"
    assert "Collections" in _labels(protocol, monkeypatch, 1, 11, _typed(" "))


def test_suggesting_on_separator_switched_off(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _labels(protocol, monkeypatch, 6, 11, _typed(" "), CompletionConfig(suggest_on_separator=False)) == []


def test_ctrl_space_while_suggesting_on_separator_is_off(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    labels = _labels(protocol, monkeypatch, 6, 11, ASKED, CompletionConfig(suggest_on_separator=False))

    assert "level=" in labels


def test_signature_help_while_suggesting_on_separator_is_off(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    lsp, document = protocol
    monkeypatch.setattr(lsp.robot_completion, "get_config", lambda document: _both_off())

    result = lsp.robot_signature_help.collect(
        lsp.robot_signature_help,
        document,
        Position(line=6, character=11),
        SignatureHelpContext(
            trigger_kind=SignatureHelpTriggerKind.TRIGGER_CHARACTER, trigger_character=" ", is_retrigger=False
        ),
    )

    assert result is not None
    assert result.signatures[0].label.startswith("(message")


# --- A space inside a cell opens the completion list ---


def test_keyword_name_with_spaces(protocol: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # "    Should Be "
    assert "Should Be Equal" in _labels(protocol, monkeypatch, 8, 14, _typed(" "), _both_off())
