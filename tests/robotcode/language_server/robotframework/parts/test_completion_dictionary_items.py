"""Tests for the completion of dictionary keys and list indices in variable item access."""

from pathlib import Path
from typing import Callable, Dict

from robotcode.core.lsp.types import CompletionList, Position, TextEdit
from robotcode.core.text_document import TextDocument
from robotcode.language_server.robotframework.protocol import (
    RobotLanguageServerProtocol,
)

SUITE = r"""*** Variables ***
&{MY_DICT}        key1=value1    key2=value2
&{USER1}          name=John      age=30
@{MY_LIST}        a    b    c
${MY_SCALAR}      just a string
&{SPECIAL}        a$b=1          c[d=2
&{USER2}          keys=k         name=n         class=c
&{A DICT}         x=1            y=2

*** Test Cases ***
Access Dict
    Log    ${MY_DICT}[
    Log    ${MY_DICT}[key1]
    Log    ${MY_LIST}[
    Log    ${MY_SCALAR}[
    Log    ${USER1.
    Log    ${USER1.name}
    Log    ${MY_DICT}[key1] ${MY_DICT}[
    Log    ${SPECIAL}[
    Log    ${USER2.
    Log    ${USER2}[
    Log    ${A DICT.
    Log    ${USER1.name.foo}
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


def _apply(
    protocol: RobotLanguageServerProtocol,
    document: TextDocument,
    position: Position,
    label: str,
) -> str:
    """Apply the item-access completion with the given label to its line and return the new line."""
    result = protocol.robot_completion.collect(protocol.completion, document, position, None)
    assert result is not None
    items = result.items if isinstance(result, CompletionList) else result
    item = next(
        i for i in items if i.label == label and isinstance(i.text_edit, TextEdit) and i.detail == "Dictionary Key"
    )
    assert isinstance(item.text_edit, TextEdit)
    edit = item.text_edit
    line = SUITE.splitlines()[position.line]
    return line[: edit.range.start.character] + edit.new_text + line[edit.range.end.character :]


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


def test_keys_with_special_characters_are_escaped(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${SPECIAL}[")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${SPECIAL}[")))

    # A sigil or bracket in the key is escaped so the key is taken literally, not resolved.
    assert offered == {"a$b": r"a\$b]", "c[d": r"c\[d]"}


def test_dot_completion_excludes_methods_and_keywords(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${USER2.")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${USER2.")))

    # `keys` collides with the dict method and `class` is a Python keyword: neither is reachable
    # through the dot syntax, so only `name` is offered.
    assert offered == {"name": "name"}


def test_bracket_completion_keeps_all_keys(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${USER2}[")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${USER2}[")))

    # Bracket access takes the key literally, so even `keys` and `class` are valid there.
    assert offered == {"keys": "keys]", "name": "name]", "class": "class]"}


def test_spaces_in_base_name_are_allowed_in_dot_syntax(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${A DICT.")

    offered = _offered(protocol, document, Position(line=line, character=len("    Log    ${A DICT.")))

    assert offered == {"x": "x", "y": "y"}


def test_dot_completion_replaces_only_the_current_member(
    protocol: RobotLanguageServerProtocol,
    open_temp_document: Callable[[Path], TextDocument],
    tmp_path: Path,
) -> None:
    document = _open(open_temp_document, tmp_path)
    line = _line_of("    Log    ${USER1.name.foo}")

    # Cursor right after the first dot; accepting another key must replace only `name`,
    # leaving the trailing `.foo}` untouched.
    new_line = _apply(protocol, document, Position(line=line, character=len("    Log    ${USER1.")), label="age")

    assert new_line == "    Log    ${USER1.age.foo}"
