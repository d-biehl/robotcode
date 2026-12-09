import io
import threading
from pathlib import Path
from typing import Any, List

import robot

from robotcode.debugger.dap_types import Event, Source, SourceBreakpoint, StoppedEvent
from robotcode.debugger.debugger import Debugger

# The outer IF's condition is false, so neither its branch nor the IF inside it runs (#523).
SUITE = """\
*** Test Cases ***
T
    Paused

*** Keywords ***
Paused
    ${has_token}=    Set Variable    ${False}
    IF    ${has_token}
        Log    unreachable
        IF    True
            Log    nested unreachable
        END
    ELSE
        Log    else branch
    END
"""
SET_VARIABLE, OUTER_IF, NESTED_IF, ELSE, LOG_IN_ELSE = 7, 8, 10, 13, 14


def _stops(tmp_path: Path, breakpoint_line: int, steps: int) -> List[int]:
    """Runs `SUITE` in-process with a breakpoint on `breakpoint_line`, steps over `steps` times from there, then lets
    the run go on; returns the line of each stop."""
    suite = tmp_path / "suite.robot"
    suite.write_text(SUITE, encoding="utf-8")
    source = Source(path=str(suite))
    debugger = Debugger.instance
    lines: List[int] = []
    threads: List[threading.Thread] = []

    def client(thread_id: int) -> None:
        lines.append(debugger.get_stack_trace(thread_id).stack_frames[0].line)
        if len(lines) <= steps:
            debugger.next(thread_id)
        else:
            debugger.continue_all()

    def on_event(sender: Any, event: Event) -> None:
        if isinstance(event, StoppedEvent):
            assert event.body.thread_id is not None
            threads.append(threading.Thread(target=client, args=(event.body.thread_id,)))
            threads[-1].start()

    debugger.send_event.add(on_event)
    debugger.set_breakpoints(source, [SourceBreakpoint(line=breakpoint_line)])
    debugger.attached = True
    debugger.set_main_thread(threading.current_thread())
    debugger.start()
    try:
        robot.run(
            str(suite),
            listener=["robotcode.debugger.listeners.ListenerV3", "robotcode.debugger.listeners.ListenerV2"],
            output="NONE",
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
    return lines


def test_step_over_an_if_whose_branch_holds_another_if(tmp_path: Path) -> None:
    assert _stops(tmp_path, OUTER_IF, 2) == [OUTER_IF, ELSE, LOG_IN_ELSE]


def test_no_stop_at_a_breakpoint_on_an_if_in_a_branch_that_does_not_run(tmp_path: Path) -> None:
    assert _stops(tmp_path, NESTED_IF, 0) == []


def test_step_over_to_an_if_whose_condition_is_false(tmp_path: Path) -> None:
    assert _stops(tmp_path, SET_VARIABLE, 1) == [SET_VARIABLE, OUTER_IF]
