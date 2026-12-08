import asyncio
import io
import threading
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence, Tuple, Union

import pytest
import robot
from robot.api import ExecutionResult

from robotcode.debugger.dap_types import (
    Event,
    ProtocolMessage,
    Request,
    Response,
    Source,
    SourceBreakpoint,
    StoppedEvent,
)
from robotcode.debugger.debugger import Debugger
from robotcode.debugger.server import DebugAdapterServerProtocol

# What a test does at the stop, as a client's requests do: it gets the debugger and the id of the stopped thread.
Action = Callable[[Debugger, int], Any]


def _run(
    tmp_path: Path, suite_text: str, action: Action, variables: Sequence[str] = ()
) -> Tuple[Union[Any, Exception], List[str]]:
    """Runs `suite_text` in-process, stops at the line marked `# stop` and runs `action` from a second thread; returns
    what `action` returned or raised, and the messages of the tests that failed."""
    suite = tmp_path / "suite.robot"
    suite.write_text(suite_text, encoding="utf-8")
    stop_line = next(i for i, line in enumerate(suite_text.splitlines(), 1) if line.endswith("# stop"))
    source = Source(path=str(suite))
    output = tmp_path / "output.xml"
    debugger = Debugger.instance
    answer: List[Union[Any, Exception]] = []
    threads: List[threading.Thread] = []

    other_stops: List[str] = []

    def client(thread_id: int) -> None:
        try:
            answer.append(action(debugger, thread_id))
        except Exception as e:
            answer.append(e)
        finally:
            debugger.continue_all()

    def on_event(sender: Any, event: Event) -> None:
        if isinstance(event, StoppedEvent):
            assert event.body.thread_id is not None
            if threads:
                other_stops.append(f"{event.body.reason}: {event.body.description}")
                threads.append(threading.Thread(target=debugger.continue_all))
            else:
                threads.append(threading.Thread(target=client, args=(event.body.thread_id,)))
            threads[-1].start()

    debugger.send_event.add(on_event)
    debugger.set_breakpoints(source, [SourceBreakpoint(line=stop_line)])
    debugger.attached = True
    debugger.set_main_thread(threading.current_thread())
    debugger.start()
    try:
        robot.run(
            str(suite),
            listener=["robotcode.debugger.listeners.ListenerV3", "robotcode.debugger.listeners.ListenerV2"],
            variable=list(variables),
            output=str(output),
            log="NONE",
            report="NONE",
            stdout=io.StringIO(),
            stderr=io.StringIO(),
        )
    finally:
        debugger.stop()
        # the singleton keeps both for the following tests
        debugger.attached = False
        debugger.main_thread = None
        debugger.set_breakpoints(source, [])
        debugger.send_event.remove(on_event)
        for thread in threads:
            thread.join()
    assert len(answer) == 1, other_stops

    failed: List[str] = []

    def visit(suite: Any) -> None:
        failed.extend(f"{test.name}: {test.message}" for test in suite.tests if not test.passed)
        for child in suite.suites:
            visit(child)

    visit(ExecutionResult(str(output)).suite)
    return answer[0], failed


def _frame_id(debugger: Debugger, thread_id: int, frame_name: str) -> int:
    return next(f.id for f in debugger.get_stack_trace(thread_id).stack_frames if f.name == frame_name)


def _scope(debugger: Debugger, thread_id: int, frame_name: str, scope_name: str) -> int:
    scopes = debugger.get_scopes(_frame_id(debugger, thread_id, frame_name))
    return next(s.variables_reference for s in scopes if s.name == scope_name)


def _set(frame_name: str, scope_name: str, name: str, value: str) -> Action:
    def action(debugger: Debugger, thread_id: int) -> Any:
        return debugger.set_variable(_scope(debugger, thread_id, frame_name, scope_name), name, value).value

    return action


def test_a_suite_variable_set_under_suite_reaches_the_paused_keyword_and_the_test(tmp_path: Path) -> None:
    suite = """\
*** Variables ***
${SUITE_VAR}    suite

*** Test Cases ***
T
    Paused
    Should Be Equal    ${SUITE_VAR}    changed

*** Keywords ***
Paused
    No Operation    # stop
    Should Be Equal    ${SUITE_VAR}    changed
"""
    assert _run(tmp_path, suite, _set("Paused", "Suite", "${SUITE_VAR}", "'changed'")) == ("'changed'", [])


def test_a_test_variable_set_under_test_reaches_the_test(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Set Test Variable    ${count}    ${1}
    Paused
    Should Be Equal    ${count}    ${2}

*** Keywords ***
Paused
    No Operation    # stop
"""
    assert _run(tmp_path, suite, _set("Paused", "Test", "${count}", "2")) == ("2", [])


def test_a_global_variable_set_under_global_reaches_the_next_test(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
First
    Paused

Second
    Should Be Equal    ${GLOBAL_VAR}    changed

*** Keywords ***
Paused
    No Operation    # stop
"""
    answer = _run(tmp_path, suite, _set("Paused", "Global", "${GLOBAL_VAR}", "'changed'"), ["GLOBAL_VAR:global"])

    assert answer == ("'changed'", [])


def test_a_local_variable_of_an_outer_frame_changes_only_there(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Outer

*** Keywords ***
Outer
    ${x}=    Set Variable    outer
    Inner
    Should Be Equal    ${x}    changed

Inner
    ${x}=    Set Variable    inner
    No Operation    # stop
    Should Be Equal    ${x}    inner
"""
    assert _run(tmp_path, suite, _set("Outer", "Local", "${x}", "'changed'")) == ("'changed'", [])


def test_a_local_variable_of_the_paused_keyword(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    ${x}=    Set Variable    before
    No Operation    # stop
    Should Be Equal    ${x}    changed
"""
    assert _run(tmp_path, suite, _set("Paused", "Local", "${x}", "'changed'")) == ("'changed'", [])


def test_an_unknown_variable_is_not_created(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused
    Variable Should Not Exist    ${nope}

*** Keywords ***
Paused
    No Operation    # stop
    Variable Should Not Exist    ${nope}
"""
    answer, failed = _run(tmp_path, suite, _set("Paused", "Suite", "${nope}", "1"))

    assert isinstance(answer, NameError)
    assert str(answer) == "Variable '${nope}' not found in the Suite scope."
    assert failed == []


def test_a_variable_of_the_paused_keyword_is_not_set_under_suite(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused
    Variable Should Not Exist    ${x}

*** Keywords ***
Paused
    ${x}=    Set Variable    inner
    No Operation    # stop
    Should Be Equal    ${x}    inner
"""
    answer, failed = _run(tmp_path, suite, _set("Paused", "Suite", "${x}", "'changed'"))

    assert isinstance(answer, NameError)
    assert str(answer) == "Variable '${x}' not found in the Suite scope."
    assert failed == []


def test_the_test_scope_outside_a_test(tmp_path: Path) -> None:
    suite = """\
*** Settings ***
Suite Setup    Paused

*** Variables ***
${x}    suite

*** Test Cases ***
T
    Should Be Equal    ${x}    suite

*** Keywords ***
Paused
    No Operation    # stop
"""

    # the Variables view shows no Test scope outside a test, so the reference is the frame's own
    def action(debugger: Debugger, thread_id: int) -> Any:
        frame_id = _frame_id(debugger, thread_id, "Paused")
        entry = next(e for e in debugger.stack_frames if e.id == frame_id)
        return debugger.set_variable(entry.test_id, "${x}", "'changed'")

    answer, failed = _run(tmp_path, suite, action)

    assert isinstance(answer, RuntimeError)
    assert str(answer) == "No test is running."
    assert failed == []


def test_an_item_of_a_list_cannot_be_set(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    @{items}=    Create List    a    b
    No Operation    # stop
    Should Be Equal    ${items}[0]    a
"""

    def action(debugger: Debugger, thread_id: int) -> Any:
        local = debugger.get_variables(_scope(debugger, thread_id, "Paused", "Local"))
        items = next(v for v in local if v.name == "@{items}")
        return debugger.set_variable(items.variables_reference, "0", "'changed'")

    answer, failed = _run(tmp_path, suite, action)

    assert isinstance(answer, ValueError)
    assert str(answer) == "Items of lists and dictionaries cannot be set."
    assert failed == []


@pytest.mark.parametrize(
    ("value", "result", "expected"),
    [
        ("${name}", "'alice'", "alice"),
        ("${y} + 1", "2", "${2}"),
        ("['a', 'b']", "['a', 'b']", "${{['a', 'b']}}"),
    ],
)
def test_the_value_is_read_as_in_the_debug_console(tmp_path: Path, value: str, result: str, expected: str) -> None:
    suite = f"""\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    ${{name}}=    Set Variable    alice
    ${{y}}=    Set Variable    ${{1}}
    ${{x}}=    Set Variable    before
    No Operation    # stop
    Should Be Equal    ${{x}}    {expected}
"""
    assert _run(tmp_path, suite, _set("Paused", "Local", "${x}", value)) == (result, [])


def test_a_bare_word_is_not_a_value(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    ${x}=    Set Variable    before
    No Operation    # stop
    Should Be Equal    ${x}    before
"""
    answer, failed = _run(tmp_path, suite, _set("Paused", "Local", "${x}", "changed"))

    assert isinstance(answer, Exception)
    assert "changed" in str(answer)
    assert failed == []


def _set_watch(expression: str, value: str, frame_name: Optional[str] = None) -> Action:
    def action(debugger: Debugger, thread_id: int) -> Any:
        frame_id = _frame_id(debugger, thread_id, frame_name) if frame_name is not None else None
        result = debugger.set_expression(expression, value, frame_id)
        return result.value, result.variables_reference is not None

    return action


def test_a_watch_of_the_paused_keyword(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    ${x}=    Set Variable    before
    No Operation    # stop
    Should Be Equal    ${x}    changed
"""
    assert _run(tmp_path, suite, _set_watch("${x}", "'changed'")) == (("'changed'", False), [])


def test_a_watch_of_a_list_variable(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    @{items}=    Create List    a
    No Operation    # stop
    Should Be Equal    ${items}    ${{['b', 'c']}}
"""
    assert _run(tmp_path, suite, _set_watch("@{items}", "['b', 'c']")) == (("['b', 'c']", True), [])


def test_a_watch_in_the_selected_outer_frame(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Outer

*** Keywords ***
Outer
    ${x}=    Set Variable    outer
    Inner
    Should Be Equal    ${x}    changed

Inner
    ${x}=    Set Variable    inner
    No Operation    # stop
    Should Be Equal    ${x}    inner
"""
    assert _run(tmp_path, suite, _set_watch("${x}", "'changed'", "Outer")) == (("'changed'", False), [])


@pytest.mark.parametrize("expression", ["${items}[0]", "${a}${b}", "${${inner}}", "len(${items})"])
def test_a_watch_that_is_not_a_whole_variable(tmp_path: Path, expression: str) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    @{items}=    Create List    a
    ${a}=    Set Variable    a
    ${b}=    Set Variable    b
    ${inner}=    Set Variable    a
    No Operation    # stop
    Should Be Equal    ${items}    ${{['a']}}
    Should Be Equal    ${a}    a
"""
    answer, failed = _run(tmp_path, suite, _set_watch(expression, "'changed'"))

    assert isinstance(answer, ValueError)
    assert str(answer) == f"Only whole variables (${{name}}, @{{name}}, &{{name}}) can be set, not '{expression}'."
    assert failed == []


@pytest.mark.parametrize("expression", ["${nope}", "${obj.attr}"])
def test_a_watch_of_a_variable_that_does_not_exist(tmp_path: Path, expression: str) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    No Operation    # stop
    Variable Should Not Exist    ${nope}
"""
    answer, failed = _run(tmp_path, suite, _set_watch(expression, "'changed'"))

    assert isinstance(answer, NameError)
    assert str(answer) == f"Variable '{expression}' not found in the Local scope."
    assert failed == []


def test_a_watch_of_a_variable_of_the_paused_keyword_in_the_outer_frame(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Outer

*** Keywords ***
Outer
    Inner
    Variable Should Not Exist    ${y}

Inner
    ${y}=    Set Variable    inner
    No Operation    # stop
    Should Be Equal    ${y}    inner
"""
    answer, failed = _run(tmp_path, suite, _set_watch("${y}", "'changed'", "Outer"))

    assert isinstance(answer, NameError)
    assert str(answer) == "Variable '${y}' not found in the Local scope."
    assert failed == []


def test_a_set_expression_request_to_the_server(tmp_path: Path) -> None:
    suite = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    ${x}=    Set Variable    before
    No Operation    # stop
    Should Be Equal    ${x}    changed
"""

    def action(debugger: Debugger, thread_id: int) -> Any:
        protocol = DebugAdapterServerProtocol()
        sent: List[ProtocolMessage] = []
        setattr(protocol, "send_message", sent.append)

        async def request() -> None:
            # the arguments as they come from the client's JSON
            protocol.handle_request(
                Request(seq=1, command="setExpression", arguments={"expression": "${x}", "value": "'changed'"})
            )
            while not sent:
                await asyncio.sleep(0.01)

        try:
            asyncio.run(request())
        finally:
            debugger.send_event.remove(protocol.on_debugger_send_event)
        return sent

    sent, failed = _run(tmp_path, suite, action)

    assert isinstance(sent, list)
    assert len(sent) == 1
    response = sent[0]
    assert isinstance(response, Response)
    assert response.success
    assert response.command == "setExpression"
    assert response.body is not None
    assert response.body.value == "'changed'"
    assert failed == []
