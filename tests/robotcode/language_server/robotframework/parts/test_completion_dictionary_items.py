"""Tests for the completion of dictionary keys and list indices in variable item access."""

from pathlib import Path
from typing import Callable, Dict

from robotcode.core.lsp.types import CompletionList, Position, TextEdit
from robotcode.core.text_document import TextDocument
from robotcode.language_server.robotframework.protocol import (
    RobotLanguageServerProtocol,
)

SUITE = """\
*** Variables ***
&{MY_DICT}        key1=value1    key2=value2
&{USER1}          name=John      age=30
@{MY_LIST}        a    b    c
${MY_SCALAR}      just a string

*** Test Cases ***
Access Dict
    Log    ${MY_DICT}[
    Log    ${MY_DICT}[key1]
    Log    ${MY_LIST}[
    Log    ${MY_SCALAR}[
    Log    ${USER1.
    Log    ${USER1.name}
    Log    ${MY_DICT}[key1] ${MY_DICT}[
"""


def _offered(protocol: RobotLanguageServerProtocol, document: TextDocument, position: Position) -> Dict[str, str]:
    """Return the dictionary-key / list-index completions as a label -> inserted-text mapping.

    Other completions that fire at the same position (e.g. keyword named arguments) are
    filtered out so the tests only look at the item-access completions this feature adds.
    """
    result = protocol.robot_completion.collect(protocol.completion, document, position, None)

    if result is None:
        return {}

    items = result.items if isinstance(result, CompletionList) else result
    return {
        item.label: item.text_edit.new_text
        for item in items
        if isinstance(item.text_edit, TextEdit) and item.detail in ("Dictionary Key", "List Index")
    }


def _open(
    open_temp_document: Callable[[Path], TextDocument], tmp_path: Path, name: str = "dict_items.robot"
) -> TextDocument:
    file = tmp_path / name
    file.write_text(SUITE, encoding="utf-8")
    return open_temp_document(file)


def _line_of(text: str) -> int:
    return SUITE.splitlines().index(text)


def test_dict_keys_are_offered_after_opening_bracket(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${MY_DICT}[")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${MY_DICT}[")))

    # The keys are offered and the closing bracket is added since none is present.
    assert offered == {"key1": "key1]", "key2": "key2]"}


def test_dict_keys_are_offered_while_typing_a_key(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${MY_DICT}[key1]")

    # Cursor placed right after the opening bracket, before the existing key.
    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${MY_DICT}[")))

    # A closing bracket already exists, so it is not added again.
    assert offered == {"key1": "key1", "key2": "key2"}


def test_list_indices_are_offered(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${MY_LIST}[")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${MY_LIST}[")))

    assert offered == {"0": "0]", "1": "1]", "2": "2]"}


def test_scalar_string_offers_no_items(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${MY_SCALAR}[")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${MY_SCALAR}[")))

    assert offered == {}


def test_dict_keys_are_offered_in_extended_dot_syntax(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${USER1.")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${USER1.")))

    # The extended variable syntax reads dict keys too; only identifier-like keys are reachable.
    assert offered == {"name": "name", "age": "age"}


def test_dict_keys_are_offered_in_extended_dot_syntax_with_closing_brace(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${USER1.name}")

    # Cursor right after the dot, before the existing member name and closing brace.
    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${USER1.")))

    assert offered == {"name": "name", "age": "age"}


def test_second_item_access_in_the_same_token(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${MY_DICT}[key1] ${MY_DICT}[")

    # Both accesses are a single argument token (only one space between them); the keys must be
    # offered for the trailing access, not just the first one.
    offered = _offered(
        protocol, document, Position(line=line, character=len("    Log    ${MY_DICT}[key1] ${MY_DICT}["))
    )

    assert offered == {"key1": "key1]", "key2": "key2]"}


def test_no_items_before_the_bracket(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${MY_DICT}[")

    # Cursor still inside the variable name, before the bracket: the normal
    # variable completion applies, not dictionary item completion.
    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${MY_DICT")))

    assert "key1" not in offered
    assert "key2" not in offered
