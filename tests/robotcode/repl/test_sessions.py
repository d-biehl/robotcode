"""`robotcode session`: REPL and debug sessions in the background, driven input by input.

The `session` commands run in the test's process through the `robotcode` command, as
an agent calls them; each session runs in a process of its own, as `session start`
starts it. Sessions that tests share are started once per module.
"""

import dataclasses
import json
import multiprocessing
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from multiprocessing.connection import Client
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterator, List, Optional

import click
import platformdirs
import pytest
from click.testing import CliRunner, Result

from robotcode.cli import robotcode as robotcode_cli
from robotcode.core.utils.process import pid_exists
from robotcode.repl import _session, session_cli
from robotcode.repl._session import (
    AnswerStatus,
    OutputAnswer,
    Request,
    SessionEntry,
    SessionKind,
    SessionRequest,
    SessionState,
    StateAnswer,
    open_sessions,
    read_entry,
    sessions_dir,
)

if sys.platform == "win32":
    import _winapi

_DEBUG_SUITE = """\
*** Test Cases ***
Passes
    ${x}=    Set Variable    42
    Log    x is ${x}

Fails First
    Fail    first

Fails Second
    Fail    second
"""

# A loop of short steps, so that a pause comes at the next keyword soon.
_LOOP_SUITE = """\
*** Test Cases ***
Loop
    Log    before
    FOR    ${i}    IN RANGE    100
        Log To Console    round ${i}
        Sleep    0.1s
    END
"""

# A run that goes on for a moment after its stop at line 3.
_SLEEP_SUITE = """\
*** Test Cases ***
Sleeps
    Log    before
    Sleep    1s
    Log    after
"""


def _robotcode(*args: str) -> Result:
    return CliRunner().invoke(robotcode_cli, list(args), catch_exceptions=False)


def _started(result: Result) -> str:
    """The ID of the session that `session start` printed."""
    match = re.match(r"Started session (\S+)\.", result.stdout)
    assert match is not None, result.output
    return match.group(1)


def _touch(path: Path) -> str:
    """A statement that creates the file `path`, by which a test sees how far an input has come."""
    return f"Evaluate    __import__('pathlib').Path('{path.as_posix()}').touch()"


def _waiting_for(path: Path) -> str:
    """A statement that waits for the file `path`, by which a test lets an input go on at the right moment."""
    exists = f"__import__('pathlib').Path('{path.as_posix()}').exists()"
    return f"Wait Until Keyword Succeeds    30s    50ms    Should Be True    {exists}"


def _wait_for_file(path: Path) -> None:
    deadline = time.monotonic() + 30
    while not path.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert path.exists()


@pytest.fixture(scope="module")
def session_project(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The project folder the sessions of a module run in, out of reach of the developer's configuration."""
    project = tmp_path_factory.mktemp("session-project")
    (project / "robot.toml").write_text("", encoding="utf-8")
    (project / "debug.robot").write_text(_DEBUG_SUITE, encoding="utf-8")
    (project / "loop.robot").write_text(_LOOP_SUITE, encoding="utf-8")
    (project / "sleep.robot").write_text(_SLEEP_SUITE, encoding="utf-8")
    with pytest.MonkeyPatch.context() as mp:
        mp.chdir(project)
        mp.setenv("XDG_CONFIG_HOME", str(project / "config"))
        mp.delenv("ROBOT_OPTIONS", raising=False)
        yield project


@pytest.fixture(scope="module")
def started(session_project: Path) -> Iterator[List[str]]:
    """The IDs of the sessions a module starts; those still open at its end are stopped."""
    ids: List[str] = []
    yield ids
    for session_id in ids:
        if read_entry(session_id) is not None:
            _robotcode("session", "stop", session_id)


@pytest.fixture(scope="module")
def repl_session(started: List[str]) -> str:
    result = _robotcode("session", "start", "repl")
    assert result.exit_code == 0, result.output
    started.append(_started(result))
    return started[-1]


def _process_ends(pid: int) -> bool:
    """Whether the process `pid` ends within a few seconds. A session that the test's process started stays
    its child, which it has to reap, unlike a session that `robotcode session start` started."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if sys.platform == "win32":
            # Windows keeps the object of an ended process while another process has a handle to it, and `pid_exists`
            # takes that for a process that runs.
            try:
                handle = _winapi.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            except OSError:
                return True
            try:
                if _winapi.GetExitCodeProcess(handle) != _winapi.STILL_ACTIVE:
                    return True
            finally:
                _winapi.CloseHandle(handle)
        else:
            try:
                if os.waitpid(pid, os.WNOHANG)[0] == pid:
                    return True
            except ChildProcessError:
                # Reaped already.
                return True
        time.sleep(0.05)
    return False


def _start(started: List[str], *args: str) -> Result:
    result = _robotcode("session", "start", *args)
    started.append(_started(result))
    return result


def _debug_at_stop(started: List[str], project: Path, *options: str) -> str:
    """A debug session of `debug.robot` in `project` that has stopped at line 4."""
    return _started(
        _start(
            started,
            "debug",
            *options,
            "-d",
            str(project / "results"),
            "--no-break-on-exception",
            "--break",
            "debug.robot:4",
            "debug.robot",
        )
    )


def _ended_pid() -> int:
    """The process ID of a process that has ended."""
    finished = subprocess.run(
        [sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True, check=True
    )
    return int(finished.stdout)


def _set_pid(session_id: str, pid: int) -> None:
    """Write `pid` as the process ID into the file of the session `session_id`."""
    path = sessions_dir() / f"{session_id}.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "pid": pid}), encoding="utf-8")


def _slow_start(folder: Path, monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    """Let each Python process started from now on sleep `seconds` before it runs, as on a slow machine."""
    (folder / "sitecustomize.py").write_text(f"import time\ntime.sleep({seconds})\n", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(filter(None, [str(folder), os.environ.get("PYTHONPATH")])))


@pytest.fixture
def short_folder() -> Iterator[Path]:
    """A folder of its own for the files of sessions, short enough for the path of a Unix socket in it."""
    folder = Path(tempfile.mkdtemp(prefix="rc-"))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------------------
# The session process and its registry
# ---------------------------------------------------------------------------


def test_start_prints_the_id_of_the_session(repl_session: str, session_project: Path) -> None:
    assert re.fullmatch(r"repl-[0-9a-f]{8}", repl_session)
    entry = read_entry(repl_session)
    assert entry is not None
    assert entry.kind == "repl"
    assert pid_exists(entry.pid)
    assert Path(entry.project).resolve() == session_project.resolve()
    assert len(bytes.fromhex(entry.key)) == 32
    assert entry.idle_timeout == 15 * 60
    assert entry.state == "waits"
    if sys.platform != "win32":
        assert stat.S_IMODE((sessions_dir() / f"{repl_session}.json").stat().st_mode) == 0o600


def test_start_returns_once_a_slow_session_takes_commands(
    started: List[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The process takes longer to start than `--timeout`.
    _slow_start(tmp_path, monkeypatch, 2)

    result = _start(started, "repl", "--timeout", "0.2")

    assert result.exit_code in (0, 124), result.output
    assert _robotcode("session", "wait", _started(result)).exit_code == 0


def test_start_ends_a_session_that_isnt_ready_in_time(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _slow_start(tmp_path, monkeypatch, 30)
    monkeypatch.setattr(session_cli, "_STARTUP_LIMIT", 2)
    before = set(sessions_dir().glob("*"))

    began = time.monotonic()
    result = _robotcode("session", "start", "repl", "--timeout", "0.2")

    assert result.exit_code == 252, result.output
    assert "The session wasn't ready after 2 seconds and was ended." in result.output
    assert time.monotonic() - began < 15
    assert set(sessions_dir().glob("*")) == before


def test_a_new_id_differs_from_the_ids_of_open_sessions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_session, "sessions_dir", lambda: tmp_path)
    (tmp_path / "repl-00000000.json").write_text("{}", encoding="utf-8")
    drawn = iter([uuid.UUID(int=0), uuid.UUID("3f9a2c1e" + "0" * 24)])
    monkeypatch.setattr(_session, "uuid", SimpleNamespace(uuid4=lambda: next(drawn)))

    assert _session.new_session_id(SessionKind.REPL) == "repl-3f9a2c1e"


# "running": the process ID in the file belongs to another process that runs, as seen outside a sandbox with processes
# of its own, in which the session ran.
@pytest.mark.parametrize("process", ["ended", "running"])
def test_the_files_of_a_session_that_no_longer_runs_are_removed(
    process: str, short_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_session, "sessions_dir", lambda: short_folder)
    entry = SessionEntry(
        id="repl-0123abcd",
        kind=SessionKind.REPL,
        pid=_ended_pid() if process == "ended" else os.getpid(),
        address=_session._address("repl-0123abcd"),
        key="00",
        project=str(short_folder),
        started=0,
        idle_timeout=60,
        last_request=0,
    )
    (short_folder / "repl-0123abcd.json").write_text(json.dumps(dataclasses.asdict(entry)), encoding="utf-8")
    # As left when the session ended while it wrote its file.
    (short_folder / "repl-0123abcd.json.tmp").write_text("{", encoding="utf-8")
    if sys.platform != "win32":
        os.mkfifo(short_folder / "repl-0123abcd.pipe", 0o600)

    assert open_sessions() == []
    assert list(short_folder.iterdir()) == []


@pytest.mark.parametrize(
    "text",
    [
        "",
        "{",
        "[]",
        "{}",
        '{"id": "repl-0123abcd"}',
        (
            '{"id": "repl-0123abcd", "kind": "nonsense", "pid": 1, "address": "a", "key": "00", "project": "p", '
            '"started": 0, "idle_timeout": 60, "last_request": 0}'
        ),
    ],
)
def test_a_file_that_cant_be_read_counts_as_none(text: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_session, "sessions_dir", lambda: tmp_path)
    (tmp_path / "repl-0123abcd.json").write_text(text, encoding="utf-8")

    assert read_entry("repl-0123abcd") is None


@pytest.mark.skipif(sys.platform != "win32" and os.geteuid() == 0, reason="takes the right to read the file")
def test_a_command_reads_the_file_of_a_session_that_the_session_replaces(repl_session: str) -> None:
    # Windows can't open the file while the session replaces it, but a moment later it can.
    path = sessions_dir() / f"{repl_session}.json"
    if sys.platform == "win32":
        handle = _winapi.CreateFile(
            str(path), _winapi.GENERIC_READ, 0, _winapi.NULL, _winapi.OPEN_EXISTING, 0, _winapi.NULL
        )

        def release() -> None:
            _winapi.CloseHandle(handle)

    else:
        mode = stat.S_IMODE(path.stat().st_mode)
        path.chmod(0)

        def release() -> None:
            path.chmod(mode)

    timer = threading.Timer(0.2, release)
    timer.start()
    try:
        assert read_entry(repl_session) is not None
    finally:
        timer.join()


def test_a_session_answers_whose_file_has_the_id_of_an_ended_process(started: List[str]) -> None:
    # As for a command in a sandbox with processes of its own, which doesn't see the process of a session outside.
    session_id = _started(_start(started, "repl"))
    _set_pid(session_id, _ended_pid())

    result = _robotcode("session", "send", session_id, "Evaluate    6 * 7")

    assert result.exit_code == 0, result.output
    assert result.stdout == "=> 42\n"


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0, reason="takes the right to open a Unix socket from the user"
)
def test_a_session_keeps_its_files_when_a_command_may_not_open_its_socket(started: List[str]) -> None:
    # As in a sandbox that forbids the connection and doesn't see the process of the session.
    session_id = _started(_start(started, "repl"))
    _set_pid(session_id, _ended_pid())
    socket_path = sessions_dir() / f"{session_id}.sock"
    mode = stat.S_IMODE(socket_path.stat().st_mode)
    socket_path.chmod(0)
    try:
        result = _robotcode("session", "send", session_id, "Log    hello")
    finally:
        socket_path.chmod(mode)

    assert result.exit_code == 252
    assert f"Session '{session_id}' doesn't answer" in result.output
    assert _robotcode("session", "send", session_id, "Evaluate    6 * 7").stdout == "=> 42\n"


# ---------------------------------------------------------------------------
# The channel
# ---------------------------------------------------------------------------


def test_a_client_without_the_key_is_refused(repl_session: str) -> None:
    entry = read_entry(repl_session)
    assert entry is not None
    with pytest.raises(multiprocessing.AuthenticationError):
        Client(entry.address, family=_session._FAMILY, authkey=os.urandom(32))

    assert _robotcode("session", "send", repl_session, "Evaluate    2 + 3").stdout == "=> 5\n"


@pytest.mark.skipif(sys.platform == "win32", reason="the folder of the user on Windows decides who can open it")
def test_the_folder_of_the_sessions_is_open_only_to_the_user(repl_session: str) -> None:
    assert stat.S_IMODE(sessions_dir().stat().st_mode) == 0o700


def test_requests_are_served_one_at_a_time(repl_session: str) -> None:
    entry = read_entry(repl_session)
    assert entry is not None
    answers: Dict[str, OutputAnswer] = {}

    def send(name: str, line: str) -> None:
        answers[name] = session_cli._expect(OutputAnswer, entry, SessionRequest(Request.SEND, line))

    # The second line needs the variable that the first one sets at its end.
    first = threading.Thread(target=send, args=("first", "Sleep    1s\n${first}=    Set Variable    done"))
    second = threading.Thread(target=send, args=("second", "Log    first is ${first}"))
    first.start()
    time.sleep(0.2)
    second.start()
    first.join(30)
    second.join(30)

    assert answers["second"].status is AnswerStatus.PASSED, answers["second"].output
    assert "first is done" in answers["second"].output
    assert "first is done" not in answers["first"].output


# ---------------------------------------------------------------------------
# Sending inputs to a REPL session
# ---------------------------------------------------------------------------


def test_a_statement_answers_with_its_output(repl_session: str) -> None:
    result = _robotcode("session", "send", repl_session, "Evaluate    1 + 1")

    assert result.exit_code == 0
    assert result.stdout == "=> 2\n"


def test_a_failing_statement_exits_with_1(repl_session: str) -> None:
    result = _robotcode("session", "send", repl_session, "Should Be Equal    1    2")

    assert result.exit_code == 1
    assert "1 != 2" in result.stdout


def test_a_block_runs_as_a_whole_with_the_console_output(repl_session: str) -> None:
    result = _robotcode(
        "session", "send", repl_session, "FOR    ${i}    IN    a    b\n    Log To Console    round ${i}\nEND"
    )

    assert result.exit_code == 0
    assert result.stdout == "round a\nround b\n"


def test_output_written_after_an_answer_comes_with_the_next_answer(repl_session: str) -> None:
    # A thread writes to the standard output after the answer has gone, as a child process can.
    late = "Evaluate    __import__('threading').Timer(0.5, __import__('os').write, [1, b'late' + bytes([10])]).start()"
    assert _robotcode("session", "send", repl_session, late).exit_code == 0
    time.sleep(1)

    result = _robotcode("session", "send", repl_session, "Log To Console    next")

    assert result.stdout == "late\nnext\n"


def test_a_statement_with_long_output_runs_to_its_end(repl_session: str) -> None:
    # More than a pipe holds at once, so the session reads it while the statement runs.
    result = _robotcode("session", "send", repl_session, "Log To Console    ${{'x' * 3000000}}")

    assert result.exit_code == 0, result.output[:300]
    assert result.stdout.count("x") == 3000000


def test_a_block_that_a_send_leaves_unfinished_fails(repl_session: str) -> None:
    result = _robotcode(
        "session", "send", repl_session, "FOR    ${i}    IN    a    b\n    Log To Console    round ${i}"
    )

    assert result.exit_code == 1
    assert "FOR loop must have closing END." in result.stdout
    assert "round" not in result.stdout
    # The next send is an input of its own, not the rest of the block.
    result = _robotcode("session", "send", repl_session, "Log To Console    next input")
    assert result.exit_code == 0
    assert result.stdout == "next input\n"


def test_dot_commands_can_only_be_sent_on_their_own(repl_session: str) -> None:
    result = _robotcode("session", "send", repl_session, ".vars --user\n.vars")

    assert result.exit_code == 1
    assert result.stdout == "[ ERROR ] Dot-commands can only be sent on their own.\n"


def test_the_session_keeps_its_state_between_sends(repl_session: str) -> None:
    _robotcode("session", "send", repl_session, "${order}=    Set Variable    order-4711")
    result = _robotcode("session", "send", repl_session, "Log    ${order}")

    assert "order-4711" in result.stdout


def test_wait_prints_the_rest_after_a_timeout_with_the_exit_code_of_send(repl_session: str) -> None:
    result = _robotcode("session", "send", "--timeout", "0.5", repl_session, "Sleep    1.5s\nFail    late")
    assert result.exit_code == 124
    assert "session wait" in result.stderr

    result = _robotcode("session", "wait", repl_session)

    assert result.exit_code == 1
    assert "late" in result.stdout


def test_interrupt_fails_the_statement_that_runs(repl_session: str) -> None:
    assert _robotcode("session", "send", "--timeout", "0.5", repl_session, "Sleep    30s").exit_code == 124

    assert _robotcode("session", "interrupt", repl_session).exit_code == 0
    result = _robotcode("session", "wait", repl_session)

    assert result.exit_code == 1
    assert "Execution interrupted" in result.stdout


def test_send_of_one_variable_shows_its_value(repl_session: str) -> None:
    assert _robotcode("session", "send", repl_session, "${shown}=    Set Variable    hello").exit_code == 0

    result = _robotcode("session", "send", repl_session, "${shown}")

    assert result.exit_code == 0
    assert result.stdout.strip() == "=> 'hello'"


def test_send_of_an_unknown_variable_fails(repl_session: str) -> None:
    result = _robotcode("session", "send", repl_session, "${nope}")

    assert result.exit_code == 1
    assert "Variable '${nope}' not found." in result.stdout
    assert "=>" not in result.stdout


def test_interrupt_stops_a_running_expression(repl_session: str) -> None:
    assert _robotcode("session", "send", "--timeout", "0.5", repl_session, "${{time.sleep(30)}}").exit_code == 124

    assert _robotcode("session", "interrupt", repl_session).exit_code == 0
    result = _robotcode("session", "wait", repl_session)

    assert result.exit_code == 1
    assert "Execution interrupted" in result.stdout
    # The session goes on.
    assert _robotcode("session", "send", repl_session, "Evaluate    1 + 1").exit_code == 0


def test_json_carries_the_output_and_the_status(repl_session: str) -> None:
    result = _robotcode("--format", "json", "session", "send", repl_session, "Evaluate    1 + 1")
    assert json.loads(result.stdout) == {"output": "=> 2\n", "status": "passed"}

    result = _robotcode("--format", "json", "session", "wait", repl_session)
    assert json.loads(result.stdout) == {"output": "", "status": "passed"}


def test_an_unknown_session_exits_with_252() -> None:
    result = _robotcode("session", "send", "repl-0d1e2f3a", "Log    hello")

    assert result.exit_code == 252
    assert "No session 'repl-0d1e2f3a' is open." in result.output


# ---------------------------------------------------------------------------
# Where sessions can't run
# ---------------------------------------------------------------------------


def test_start_says_why_where_the_folder_of_the_sessions_cant_be_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A file in the place of the folder keeps it from being created, as a read-only folder does in a sandbox.
    (tmp_path / "robotcode").write_text("", encoding="utf-8")
    monkeypatch.setenv("ROBOTCODE_SESSIONS_DIR", str(tmp_path / "robotcode" / "sessions"))

    result = _robotcode("session", "start", "repl")

    assert result.exit_code == 252, result.output
    assert f"Can't create the files of the session in {tmp_path / 'robotcode' / 'sessions'}: " in result.output
    assert "Traceback" not in result.output
    listed = _robotcode("session", "list")
    assert listed.exit_code == 0, listed.output
    assert listed.stdout == "No session is open.\n"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows opens the channel of a session outside its folder")
def test_start_says_why_where_the_session_cant_open_its_channel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A path too long for a Unix socket keeps the session from opening its channel, as a sandbox that forbids sockets
    # does.
    monkeypatch.setenv("ROBOTCODE_SESSIONS_DIR", str(tmp_path / ("x" * 100)))

    result = _robotcode("session", "start", "repl")

    assert result.exit_code == 252, result.output
    assert "[ ERROR ] Can't open the channel of the session at " in result.output
    assert "Traceback" not in result.output
    assert open_sessions() == []


def test_a_session_that_cant_write_its_file_says_why(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # As in the sandbox of an agent on Windows, where `session start` finds nothing against the folder.
    def refuse(entry: SessionEntry) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(_session, "_write_entry", refuse)
    monkeypatch.setattr(_session, "_take_pipe", lambda session_id, holder: 0)
    session_id = _session.new_session_id(SessionKind.REPL)

    expected = f"Can't create the files of the session in {sessions_dir()}: Permission denied."
    with pytest.raises(_session.SessionError, match=re.escape(expected)):
        _session.SessionServer(session_id, SessionKind.REPL, tmp_path, 60, None)

    assert _session._channel_gone(_session._address(session_id))


def test_a_session_that_cant_take_its_output_says_why(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_session, "sessions_dir", lambda: tmp_path)
    session_id = "repl-0123abcd"
    # Without the pipe on Linux and macOS; on Windows, the process that held it has ended.
    if sys.platform == "win32":
        # Its handle, which this test keeps open, keeps Windows from giving its process ID to another process.
        ended = subprocess.Popen([sys.executable, "-c", ""])
        ended.wait()
        holder: Optional[_session.PipeHolder] = _session.PipeHolder(ended.pid, 4)
        expected = f"Can't take the output of the session from process {ended.pid}: "
    else:
        holder = None
        expected = f"Can't open the output of the session at {tmp_path / f'{session_id}.pipe'}: No such file"

    with pytest.raises(_session.SessionError, match=re.escape(expected)):
        _session.SessionServer(session_id, SessionKind.REPL, tmp_path, 60, holder)

    assert list(tmp_path.iterdir()) == []


def test_a_session_process_that_cant_be_started_leaves_no_files(
    session_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(command: List[str], stdout: int, env: Dict[str, str]) -> None:
        raise OSError(7, "Argument list too long")

    monkeypatch.setattr(_session, "sessions_dir", lambda: tmp_path)
    monkeypatch.setattr("robotcode.repl.session_cli.start_session_process", refuse)

    with pytest.raises(OSError, match="Argument list too long"):
        _robotcode("session", "start", "repl")

    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(sys.platform != "linux", reason="only Linux takes the folder of the sessions from the environment")
def test_no_warning_without_a_runtime_folder_in_the_environment(session_project: Path) -> None:
    # As in a container. In a process of its own, as pytest catches the warnings of its own process.
    env = {
        name: value for name, value in os.environ.items() if name not in ("XDG_RUNTIME_DIR", "ROBOTCODE_SESSIONS_DIR")
    }
    result = subprocess.run(
        [sys.executable, "-m", "robotcode.cli", "session", "list"],
        capture_output=True,
        text=True,
        env=env,
        cwd=session_project,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "RuntimeDirWarning" not in result.stderr


# ---------------------------------------------------------------------------
# The folder of the sessions from the environment
# ---------------------------------------------------------------------------


@pytest.fixture
def sessions_folder(short_folder: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`short_folder` as the folder of the sessions, set by `ROBOTCODE_SESSIONS_DIR`."""
    monkeypatch.setenv("ROBOTCODE_SESSIONS_DIR", str(short_folder))
    return short_folder


def test_a_folder_set_in_the_environment_holds_the_sessions(sessions_folder: Path, session_project: Path) -> None:
    session_id = _started(_robotcode("session", "start", "repl"))
    try:
        assert (sessions_folder / f"{session_id}.json").is_file()
        assert session_id in _robotcode("session", "list").stdout
    finally:
        _robotcode("session", "stop", session_id)


def test_a_command_without_the_variable_doesnt_list_the_sessions_of_the_folder(
    sessions_folder: Path, session_project: Path
) -> None:
    session_id = _started(_robotcode("session", "start", "repl"))
    try:
        env = {name: value for name, value in os.environ.items() if name != "ROBOTCODE_SESSIONS_DIR"}
        listed = subprocess.run(
            [sys.executable, "-m", "robotcode.cli", "session", "list"],
            capture_output=True,
            text=True,
            env=env,
            cwd=session_project,
            check=False,
        )

        assert listed.returncode == 0, listed.stderr
        assert session_id not in listed.stdout
    finally:
        _robotcode("session", "stop", session_id)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no mode bits")
def test_a_missing_folder_is_created_open_only_to_the_user(
    short_folder: Path, session_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = short_folder / "new" / "s"
    monkeypatch.setenv("ROBOTCODE_SESSIONS_DIR", str(folder))

    session_id = _started(_robotcode("session", "start", "repl"))
    try:
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    finally:
        _robotcode("session", "stop", session_id)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no mode bits")
def test_a_folder_that_exists_keeps_its_mode(sessions_folder: Path, session_project: Path) -> None:
    sessions_folder.chmod(0o755)

    session_id = _started(_robotcode("session", "start", "repl"))
    try:
        assert stat.S_IMODE(sessions_folder.stat().st_mode) == 0o755
        assert stat.S_IMODE((sessions_folder / f"{session_id}.json").stat().st_mode) == 0o600
    finally:
        _robotcode("session", "stop", session_id)


def test_an_empty_value_keeps_the_folder_of_platformdirs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROBOTCODE_SESSIONS_DIR", "")

    assert sessions_dir() == Path(platformdirs.user_runtime_dir("robotcode", appauthor=False), "sessions")


# ---------------------------------------------------------------------------
# Listing and ending sessions
# ---------------------------------------------------------------------------


def test_list_shows_the_open_sessions_and_stop_ends_one(
    repl_session: str, started: List[str], session_project: Path
) -> None:
    result = _start(started, "repl")
    other = _started(result)
    # Without the prompt the session waits at: printed after the output, it would look like one to type at.
    assert result.stdout == f"Started session {other}.\n"

    text = _robotcode("session", "list").stdout
    listed = json.loads(_robotcode("--format", "json", "session", "list").stdout)

    for session_id in (repl_session, other):
        assert re.search(rf"^{session_id}  .+  waits  1[45]:\d\d$", text, re.MULTILINE), text
    [entry] = [entry for entry in listed if entry["id"] == other]
    assert Path(entry["project"]).resolve() == session_project.resolve()
    assert entry["state"] == "waits"
    assert 14 * 60 <= entry["time_left"] <= 15 * 60

    pid = read_entry(other).pid  # type: ignore[union-attr]
    assert _robotcode("session", "stop", other).exit_code == 0

    assert other not in _robotcode("session", "list").stdout
    assert read_entry(other) is None
    assert _process_ends(pid)


def test_stop_ends_a_repl_session_while_a_statement_runs(started: List[str]) -> None:
    session_id = _started(_start(started, "repl"))
    assert _robotcode("session", "send", "--timeout", "0.5", session_id, "Sleep    30s").exit_code == 124
    pid = read_entry(session_id).pid  # type: ignore[union-attr]

    began = time.monotonic()
    result = _robotcode("session", "stop", session_id)

    assert result.exit_code == 0, result.output
    assert time.monotonic() - began < 10
    assert read_entry(session_id) is None
    assert _process_ends(pid)


def test_stop_needs_an_id_or_an_option() -> None:
    result = _robotcode("session", "stop")

    assert result.exit_code == 252
    assert "Give the ID of a session, --project or --all." in result.output


def test_stop_project_ends_the_sessions_of_the_project(
    tmp_path: Path, started: List[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    project_a, project_b = tmp_path / "a", tmp_path / "b"
    for project in (project_a, project_b):
        project.mkdir()
        (project / "robot.toml").write_text("", encoding="utf-8")
    (project_b / "suite.robot").write_text("*** Test Cases ***\nT\n    Log    hello\n", encoding="utf-8")

    monkeypatch.chdir(project_a)
    in_a = _started(_start(started, "repl"))
    # Started in project A, a debug run of a suite of project B belongs to project A.
    debug_in_a = _started(
        _start(started, "debug", "-d", str(tmp_path / "results"), "--stop-on-entry", str(project_b / "suite.robot"))
    )
    monkeypatch.chdir(project_b)
    in_b = _started(_start(started, "repl"))

    monkeypatch.chdir(project_a)
    result = _robotcode("session", "stop", "--project")

    assert result.exit_code == 0, result.output
    assert result.stdout == f"Stopped session {in_a}.\nStopped session {debug_in_a}.\n"
    assert read_entry(in_a) is None
    assert read_entry(debug_in_a) is None
    assert read_entry(in_b) is not None


def test_stop_all_ends_all_sessions_of_the_user(
    sessions_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A folder of sessions of its own, so that `--all` doesn't end the sessions the module shares.
    ids: List[str] = []
    try:
        for name in ("a", "b"):
            (tmp_path / name).mkdir()
            (tmp_path / name / "robot.toml").write_text("", encoding="utf-8")
            monkeypatch.chdir(tmp_path / name)
            ids.append(_started(_robotcode("session", "start", "repl")))

        result = _robotcode("session", "stop", "--all")

        assert result.exit_code == 0, result.output
        assert result.stdout == "".join(f"Stopped session {session_id}.\n" for session_id in ids)
        assert open_sessions() == []
    finally:
        for session_id in ids:
            if read_entry(session_id) is not None:
                _robotcode("session", "stop", session_id)


def test_an_idle_session_ends(started: List[str]) -> None:
    session_id = _started(_start(started, "repl", "--idle-timeout", "0.03"))

    deadline = time.monotonic() + 15
    while read_entry(session_id) is not None and time.monotonic() < deadline:
        time.sleep(0.1)

    assert read_entry(session_id) is None


def test_a_statement_that_runs_keeps_an_idle_session_open(started: List[str]) -> None:
    session_id = _started(_start(started, "repl", "--idle-timeout", "0.03"))
    assert _robotcode("session", "send", "--timeout", "0.5", session_id, "Sleep    4s").exit_code == 124

    time.sleep(2.5)

    assert read_entry(session_id) is not None
    assert _robotcode("session", "wait", session_id).exit_code == 0


# ---------------------------------------------------------------------------
# Debug sessions
# ---------------------------------------------------------------------------


def test_a_debug_session_is_ready_at_its_first_stop_and_stays_open_after_its_run(
    started: List[str], session_project: Path
) -> None:
    result = _start(
        started,
        "debug",
        "-d",
        str(session_project / "results"),
        "--no-break-on-exception",
        "--break",
        "debug.robot:4",
        "debug.robot",
    )
    session_id = _started(result)
    assert result.exit_code == 0
    assert "* breakpoint" in result.stdout

    answer = json.loads(_robotcode("--format", "json", "session", "send", session_id, ".vars --user").stdout)
    assert answer["status"] == "passed"
    assert "${x} = '42'" in answer["output"]

    # A whole input at a stop as well.
    result = _robotcode("session", "send", session_id, "FOR    ${i}    IN    a    b\n    Log    round ${i}\nEND")
    assert result.exit_code == 0
    assert "round a" in result.stdout
    assert "round b" in result.stdout

    result = _robotcode("session", "send", session_id, ".continue")

    assert "3 tests, 1 passed, 2 failed" in result.stdout
    # The session stays open until it is stopped.
    entry = read_entry(session_id)
    assert entry is not None
    assert entry.state == "ended"
    assert "ended" in _robotcode("session", "list").stdout
    assert _robotcode("session", "stop", session_id).exit_code == 0
    assert read_entry(session_id) is None


def test_a_keyword_that_fails_at_a_stop_exits_with_1(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)

    result = _robotcode("session", "send", session_id, "Fail    boom at the stop")

    assert result.exit_code == 1
    assert "boom at the stop" in result.stdout
    # The run stays at its stop.
    assert _robotcode("session", "send", session_id, "Log    still at the stop").exit_code == 0


def test_a_second_stop_in_a_test_starts_with_its_line(started: List[str], session_project: Path) -> None:
    result = _start(
        started,
        "debug",
        "-d",
        str(session_project / "results"),
        "--no-break-on-exception",
        "--break",
        "debug.robot:3",
        "--break",
        "debug.robot:4",
        "debug.robot",
    )
    session_id = _started(result)
    # The first stop breaks off the line that names the test.
    assert not any("Passes" in line and "* breakpoint" in line for line in result.stdout.splitlines()), result.stdout

    answer = json.loads(_robotcode("--format", "json", "session", "send", session_id, ".continue").stdout)

    assert answer["output"].startswith("* breakpoint"), answer["output"]


def test_pass_execution_and_skip_at_a_stop_dont_fail(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)

    assert _robotcode("session", "send", session_id, "Pass Execution    passed at the stop").exit_code == 0
    assert _robotcode("session", "send", session_id, "Skip    skipped at the stop").exit_code == 0


def _results_can_be_read(project: Path) -> bool:
    return _robotcode("results", "summary", "-o", str(project / "results" / "output.xml")).exit_code == 0


def test_an_idle_debug_session_aborts_its_run(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project, "--idle-timeout", "0.03")

    deadline = time.monotonic() + 15
    while read_entry(session_id) is not None and time.monotonic() < deadline:
        time.sleep(0.1)

    assert read_entry(session_id) is None
    assert _results_can_be_read(session_project)


def test_stop_at_a_stop_leaves_a_result_that_can_be_read(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)

    assert _robotcode("session", "stop", session_id).exit_code == 0

    assert _results_can_be_read(session_project)


def test_abort_in_a_session_ends_the_run_with_exit_code_253(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)

    result = _robotcode("session", "send", session_id, ".abort")

    assert "The run has ended with exit code 253." in result.stderr, result.output
    assert _robotcode("session", "result", session_id).stdout == "253\n"
    assert _results_can_be_read(session_project)


def test_send_of_a_variable_at_a_stop(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)

    known = _robotcode("session", "send", session_id, "${True}")
    assert known.exit_code == 0
    assert known.stdout.startswith("=> True")

    unknown = _robotcode("session", "send", session_id, "${nope}")
    assert unknown.exit_code == 1
    assert "Variable '${nope}' not found." in unknown.stdout

    assert _robotcode("session", "stop", session_id).exit_code == 0


def test_interrupt_pauses_a_debug_run_and_stop_aborts_it(started: List[str], session_project: Path) -> None:
    session_id = _started(
        _start(started, "debug", "-d", str(session_project / "results"), "--stop-on-entry", "loop.robot")
    )
    assert _robotcode("session", "send", "--timeout", "0.5", session_id, ".continue").exit_code == 124

    assert _robotcode("session", "interrupt", session_id).exit_code == 0
    result = _robotcode("session", "wait", session_id)
    assert result.exit_code == 0
    assert "* pause" in result.stdout

    result = _robotcode("session", "stop", session_id)

    assert result.exit_code == 0
    assert "aborting the run" in result.stdout
    assert read_entry(session_id) is None


# ---------------------------------------------------------------------------
# The end of a REPL or a run, status, result and restart
# ---------------------------------------------------------------------------


def _wait_for_end(session_id: str) -> None:
    """Wait until the REPL or the run of the session `session_id` has ended, or the session is gone."""
    deadline = time.monotonic() + 15
    while (entry := read_entry(session_id)) is not None and entry.state != "ended" and time.monotonic() < deadline:
        time.sleep(0.1)


def test_wait_gets_the_rest_of_a_run_that_ended_while_nothing_waited(started: List[str], session_project: Path) -> None:
    session_id = _started(
        _start(
            started,
            "debug",
            "-d",
            str(session_project / "results"),
            "--no-break-on-exception",
            "--break",
            "sleep.robot:3",
            "sleep.robot",
        )
    )
    assert _robotcode("session", "send", "--timeout", "0.2", session_id, ".continue").exit_code == 124
    _wait_for_end(session_id)

    result = _robotcode("session", "wait", session_id)

    assert result.exit_code == 0, result.output
    assert "1 test, 1 passed, 0 failed" in result.stdout
    assert "The run has ended with exit code 0." in result.stderr


def test_exit_leaves_a_repl_session_open_until_its_idle_timeout(started: List[str]) -> None:
    session_id = _started(_start(started, "repl", "--idle-timeout", "0.05"))

    _robotcode("session", "send", session_id, ".exit")

    entry = read_entry(session_id)
    assert entry is not None
    assert entry.state == "ended"
    deadline = time.monotonic() + 15
    while read_entry(session_id) is not None and time.monotonic() < deadline:
        time.sleep(0.1)
    assert read_entry(session_id) is None


def test_a_send_after_the_end_fails(started: List[str]) -> None:
    session_id = _started(_start(started, "repl"))
    _robotcode("session", "send", session_id, ".exit")

    for args in (("send", session_id, "Log    hello"), ("interrupt", session_id)):
        result = _robotcode("session", *args)

        assert result.exit_code == 252, result.output
        assert (
            f"The REPL of session '{session_id}' has ended; `robotcode session result {session_id}` prints its exit "
            f"code, and `robotcode session stop {session_id}` ends the session."
        ) in result.output


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGTERM that another process can send")
@pytest.mark.parametrize("kind", ["repl", "debug", "repl after an interrupt"])
def test_sigterm_from_outside_ends_the_session(kind: str, started: List[str], session_project: Path) -> None:
    # As at a shutdown.
    session_id = _debug_at_stop(started, session_project) if kind == "debug" else _started(_start(started, "repl"))
    if kind == "repl after an interrupt":
        assert _robotcode("session", "send", "--timeout", "0.5", session_id, "Sleep    30s").exit_code == 124
        assert _robotcode("session", "interrupt", session_id).exit_code == 0
        assert _robotcode("session", "wait", session_id).exit_code == 1
    pid = read_entry(session_id).pid  # type: ignore[union-attr]

    os.kill(pid, signal.SIGTERM)

    assert _process_ends(pid)
    assert read_entry(session_id) is None


def test_the_end_of_a_run_isnt_the_exit_code_of_the_command(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)

    result = _robotcode("session", "send", session_id, ".continue")

    # Two tests failed.
    assert result.exit_code == 0, result.output
    assert "The run has ended with exit code 2." in result.stderr
    answer = json.loads(_robotcode("--format", "json", "session", "wait", session_id).stdout)
    assert answer == {"output": "", "status": "passed", "exit_code": 2}


def test_exit_after_a_failed_statement_names_the_exit_code_of_the_repl(started: List[str]) -> None:
    session_id = _started(_start(started, "repl"))
    assert _robotcode("session", "send", session_id, "Fail    boom").exit_code == 1

    result = _robotcode("session", "send", session_id, ".exit")

    assert result.exit_code == 0, result.output
    assert "The REPL has ended with exit code 1." in result.stderr


def test_status_tells_whether_a_session_runs_waits_or_has_ended(
    started: List[str], session_project: Path, tmp_path: Path
) -> None:
    session_id = _debug_at_stop(started, session_project)
    assert _robotcode("session", "status", session_id).stdout == "waits\n"
    assert json.loads(_robotcode("--format", "json", "session", "status", session_id).stdout) == {"state": "waits"}

    written = tmp_path / "written"
    go_on = tmp_path / "go-on"
    statement = f"{_waiting_for(go_on)}\nLog    meanwhile\n{_touch(written)}\nSleep    3s"
    assert _robotcode("session", "send", "--timeout", "0.1", session_id, statement).exit_code == 124
    # Only now, so that the statement writes to the console after the answer of `send`, however long that took.
    go_on.touch()
    _wait_for_file(written)
    assert _robotcode("session", "status", session_id).stdout == "runs\n"
    # `status` took none of that output.
    assert "meanwhile" in _robotcode("session", "wait", session_id).stdout

    _robotcode("session", "send", session_id, ".continue")
    assert _robotcode("session", "status", session_id).stdout == "ended\n"


@pytest.mark.parametrize(
    ("command", "message"),
    [
        (".foo", "Unknown dot-command"),
        (".print ${nope}", "nope"),
        (".set ${nope} x", "nope"),
        (".doc", "Usage: .doc"),
        (".break", "usage: .break"),
    ],
)
def test_a_dot_command_that_cant_do_what_was_asked_exits_with_1(
    command: str, message: str, started: List[str], session_project: Path
) -> None:
    session_id = _debug_at_stop(started, session_project)

    result = _robotcode("session", "send", session_id, command)

    assert result.exit_code == 1, result.output
    assert message in result.stdout
    # The session goes on, and the next input is judged on its own.
    assert _robotcode("session", "send", session_id, ".vars").exit_code == 0


def test_result_prints_the_exit_code_once_the_run_has_ended(started: List[str], session_project: Path) -> None:
    session_id = _debug_at_stop(started, session_project)
    result = _robotcode("session", "result", session_id)
    assert result.exit_code == 252
    assert f"The run of session '{session_id}' hasn't ended yet." in result.output

    _robotcode("session", "send", session_id, ".continue")

    result = _robotcode("session", "result", session_id)
    assert result.exit_code == 0, result.output
    assert result.stdout == "2\n"
    assert json.loads(_robotcode("--format", "json", "session", "result", session_id).stdout) == {"exit_code": 2}


def test_line_breakpoint_by_file_name_stops_in_every_file_of_that_name(started: List[str], tmp_path: Path) -> None:
    for folder in ("first", "second"):
        (tmp_path / "suites" / folder).mkdir(parents=True)
        (tmp_path / "suites" / folder / "login.robot").write_text(
            "*** Test Cases ***\nT\n    Log    here\n", encoding="utf-8"
        )

    result = _start(
        started, "debug", "-d", str(tmp_path / "results"), "--break", "login.robot:3", str(tmp_path / "suites")
    )
    session_id = _started(result)

    # The stop shows the path from the current folder.
    assert "login.robot:3)" in result.stdout
    assert "login.robot:3)" in _robotcode("session", "send", session_id, ".continue").stdout
    assert "The run has ended with exit code 0." in _robotcode("session", "send", session_id, ".continue").stderr


def test_a_run_warns_about_a_breakpoint_it_never_reached(started: List[str], tmp_path: Path) -> None:
    (tmp_path / "wait.robot").write_text("*** Test Cases ***\nT\n    Sleep    1s\n", encoding="utf-8")
    result = _start(
        started,
        "debug",
        "-d",
        str(tmp_path / "results"),
        "--stop-on-entry",
        "--break",
        "nosuch.robot:5",
        str(tmp_path / "wait.robot"),
    )
    session_id = _started(result)
    assert _robotcode("session", "send", "--timeout", "0.1", session_id, ".continue").exit_code == 124

    result = _robotcode("session", "wait", session_id)

    assert "[ WARN ] Breakpoint nosuch.robot:5 was never reached." in result.stdout
    assert _robotcode("session", "result", session_id).stdout == "0\n"


def test_stop_ends_a_debug_run_that_runs(started: List[str], session_project: Path) -> None:
    session_id = _started(
        _start(started, "debug", "-d", str(session_project / "results"), "--stop-on-entry", "loop.robot")
    )
    assert _robotcode("session", "send", "--timeout", "0.5", session_id, ".continue").exit_code == 124

    # The run pauses at the next keyword, where it is aborted.
    result = _robotcode("session", "stop", session_id)

    assert result.exit_code == 0, result.output
    assert "aborting the run" in result.stdout
    assert read_entry(session_id) is None


def _entry_at(address: str) -> SessionEntry:
    """The file of a session whose process listens at `address`, without a process, for tests of the commands alone."""
    return SessionEntry(
        id="repl-0123abcd",
        kind=SessionKind.REPL,
        pid=1,
        address=address,
        key="00",
        project="project",
        started=0,
        idle_timeout=60,
        last_request=0,
    )


def test_a_command_reports_an_answer_it_doesnt_expect(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_cli, "_entry", lambda session_id: _entry_at("first"))
    monkeypatch.setattr(session_cli, "_ask", lambda to, request, timeout: StateAnswer(SessionState.WAITS))

    result = _robotcode("session", "send", "repl-0123abcd", "Log    hello")

    assert result.exit_code == 252
    assert "Session 'repl-0123abcd' gave an unexpected answer." in result.output


def _sent_signals(monkeypatch: pytest.MonkeyPatch) -> List[int]:
    """The signals that a session process sends to its main thread, which they then don't reach."""
    sent: List[int] = []
    if sys.platform == "win32":
        monkeypatch.setattr(signal, "raise_signal", sent.append)
    else:
        monkeypatch.setattr(signal, "pthread_kill", lambda thread, signum: sent.append(signum))
    return sent


def test_a_signal_waits_until_robot_framework_handles_it(monkeypatch: pytest.MonkeyPatch) -> None:
    # As for a `stop` that reaches a session process while it starts: the signal would end it at once.
    sent = _sent_signals(monkeypatch)
    handlers = iter([signal.SIG_DFL, signal.SIG_DFL, print])
    monkeypatch.setattr(signal, "getsignal", lambda signum: next(handlers))
    server: Any = SimpleNamespace(_run_ended=False)

    _session.SessionServer._signal(server, signal.SIGTERM)

    assert sent == [signal.SIGTERM]
    # It looked until it found the handler.
    assert list(handlers) == []


def test_no_signal_goes_to_a_process_whose_run_has_ended(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = _sent_signals(monkeypatch)
    monkeypatch.setattr(signal, "getsignal", lambda signum: signal.SIG_DFL)
    server: Any = SimpleNamespace(_run_ended=True)

    _session.SessionServer._signal(server, signal.SIGTERM)

    assert sent == []


class _Connection:
    """A connection to a process that answers with `answer`, or ends with it when it is an exception."""

    def __init__(self, answer: Any) -> None:
        self._answer = answer

    def __enter__(self) -> "_Connection":
        return self

    def __exit__(self, *exc_info: Any) -> None:
        pass

    def send(self, request: SessionRequest) -> None:
        pass

    def poll(self, timeout: Any) -> bool:
        return True

    def recv(self) -> Any:
        if isinstance(self._answer, BaseException):
            raise self._answer
        return self._answer


# How the end of a process reaches a command depends on the platform and on the moment.
@pytest.mark.parametrize(
    "error", [EOFError(), ConnectionResetError(), BrokenPipeError(), ConnectionRefusedError(), FileNotFoundError()]
)
def test_a_session_whose_process_ends_before_it_answers_isnt_open(
    error: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(session_cli, "connect", lambda entry: _Connection(error))

    with pytest.raises(click.ClickException, match=r"No session 'repl-0123abcd' is open\."):
        session_cli._request(_entry_at("first"), SessionRequest(Request.WAIT))


def test_a_channel_the_command_may_not_reach_says_why(monkeypatch: pytest.MonkeyPatch) -> None:
    # As in a sandbox: the session goes on, so it doesn't count as ended.
    error = PermissionError(1, "Operation not permitted")
    monkeypatch.setattr(session_cli, "connect", lambda entry: _Connection(error))

    with pytest.raises(click.ClickException, match=r"doesn't answer: .*Operation not permitted"):
        session_cli._request(_entry_at("first"), SessionRequest(Request.WAIT))


# ---------------------------------------------------------------------------
# Sessions under a wrapper
# ---------------------------------------------------------------------------

# Starts its command as Python's `subprocess` does by default, which passes on only the standard handles. Writes a line
# once the file `go` exists, while its command runs.
_WRAPPER = """\
import subprocess
import sys
import time
from pathlib import Path

here = Path(__file__).parent
if (here / "before").exists():
    sys.stdout.write((here / "before").read_text())
    sys.stdout.flush()
process = subprocess.Popen(sys.argv[2:])
while process.poll() is None:
    if (here / "go").exists() and not (here / "wrote").exists():
        print("line from the wrapper", flush=True)
        (here / "wrote").touch()
    time.sleep(0.05)
sys.exit(process.returncode)
"""


@pytest.fixture
def wrapper_project(session_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project whose `robot.toml` runs the sessions under the wrapper `w.py`."""
    (tmp_path / "w.py").write_text(_WRAPPER, encoding="utf-8")
    wrapper = [sys.executable, str(tmp_path / "w.py"), "--"]
    (tmp_path / "robot.toml").write_text(f"wrapper = {json.dumps(wrapper)}\n", encoding="utf-8")
    (tmp_path / "debug.robot").write_text(_DEBUG_SUITE, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    # Set where robotcode runs under a wrapper already, which it then doesn't start again.
    monkeypatch.delenv("ROBOTCODE_WRAPPER_APPLIED", raising=False)
    return tmp_path


def test_a_repl_session_starts_under_a_wrapper_that_starts_its_command_with_subprocess(
    started: List[str], wrapper_project: Path
) -> None:
    result = _start(started, "repl")

    assert result.exit_code == 0, result.output
    assert "hello" in _robotcode("session", "send", _started(result), "Log To Console    hello").stdout


@pytest.mark.skipif(sys.platform == "darwin", reason="the size of a FIFO can't be set on macOS")
def test_a_session_starts_under_a_wrapper_that_writes_much_before_it(started: List[str], wrapper_project: Path) -> None:
    # More than a pipe holds by default on Linux, before anything reads it.
    line = "w" * 99
    (wrapper_project / "before").write_text(1000 * f"{line}\n", encoding="utf-8")

    result = _start(started, "repl")

    assert result.exit_code == 0, result.output
    assert result.stdout.count(line) == 1000


_CHILD_WRAPPER = """\
import subprocess
import sys
import time
from pathlib import Path

# Doesn't start its command, but a process that can write to the pipe of the session as long as it runs.
pid_file = Path(sys.argv[1])
child = subprocess.Popen(
    [
        sys.executable,
        "-c",
        "import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(600)",
        str(pid_file),
    ]
)
if sys.argv[2] == "wait":
    sys.exit(child.wait())
while not pid_file.exists():
    time.sleep(0.05)
sys.exit(3)
"""


@pytest.mark.parametrize(
    ("wrapper_ends", "exit_code", "message"),
    [
        ("wait", 252, "The session wasn't ready after 5 seconds and was ended."),
        ("exit", 3, "The session ended before it was ready, with exit code 3."),
    ],
)
def test_a_start_that_fails_under_a_wrapper_ends_what_the_wrapper_started(
    wrapper_ends: str,
    exit_code: int,
    message: str,
    session_project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pid_file = tmp_path / "child.pid"
    (tmp_path / "w.py").write_text(_CHILD_WRAPPER, encoding="utf-8")
    wrapper = [sys.executable, str(tmp_path / "w.py"), str(pid_file), wrapper_ends]
    (tmp_path / "robot.toml").write_text(f"wrapper = {json.dumps(wrapper)}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ROBOTCODE_WRAPPER_APPLIED", raising=False)
    monkeypatch.setattr("robotcode.repl.session_cli._STARTUP_LIMIT", 5)
    results: List[Result] = []
    # In a thread, so that a `start` that waits for the child fails the test instead of waiting for it.
    thread = threading.Thread(
        target=lambda: results.append(_robotcode("session", "start", "repl", "--timeout", "1")), daemon=True
    )
    thread.start()
    thread.join(30)
    child = int(pid_file.read_text(encoding="utf-8"))
    try:
        assert not thread.is_alive(), "`session start` waits for the process that the wrapper started"
        assert results[0].exit_code == exit_code, results[0].output
        assert message in results[0].output
        deadline = time.monotonic() + 10
        while pid_exists(child) and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not pid_exists(child)
    finally:
        if pid_exists(child):
            os.kill(child, signal.SIGTERM)
        thread.join(10)


def _pid_from(path: Path) -> int:
    """The process ID in `path`, once a process has written it there."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            return int(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.05)
    raise AssertionError(f"No process ID in {path}")


# Ctrl-C, `kill` and a terminal that closes; on Windows a `session start` that is killed, which it can't catch.
_ABORTS: List[Optional[signal.Signals]] = (
    [None] if sys.platform == "win32" else [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]
)


@pytest.mark.parametrize("abort", _ABORTS, ids=lambda abort: "kill" if abort is None else abort.name)
def test_a_start_that_is_aborted_ends_the_session(
    abort: Optional[signal.Signals], session_project: Path, tmp_path: Path
) -> None:
    pid_file = tmp_path / "child.pid"
    (tmp_path / "w.py").write_text(_CHILD_WRAPPER, encoding="utf-8")
    wrapper = [sys.executable, str(tmp_path / "w.py"), str(pid_file), "wait"]
    (tmp_path / "robot.toml").write_text(f"wrapper = {json.dumps(wrapper)}\n", encoding="utf-8")
    env = {name: value for name, value in os.environ.items() if name != "ROBOTCODE_WRAPPER_APPLIED"}
    before = set(sessions_dir().glob("*"))
    # In a process of its own, which the test ends as a terminal or `kill` does.
    start = subprocess.Popen(
        [sys.executable, "-m", "robotcode.cli", "session", "start", "repl"],
        cwd=tmp_path,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    child: Optional[int] = None
    try:
        child = _pid_from(pid_file)
        if abort is None:
            start.kill()
        else:
            start.send_signal(abort)
        start.wait(30)
        deadline = time.monotonic() + 10
        while pid_exists(child) and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not pid_exists(child)
        if abort is not None:
            assert set(sessions_dir().glob("*")) <= before
    finally:
        if child is not None and pid_exists(child):
            os.kill(child, signal.SIGTERM)
        if start.poll() is None:
            start.kill()
            start.wait()
        for path in set(sessions_dir().glob("*")) - before:
            path.unlink(missing_ok=True)


def test_a_debug_session_starts_under_a_wrapper(started: List[str], wrapper_project: Path) -> None:
    result = _start(
        started,
        "debug",
        "-d",
        str(wrapper_project / "results"),
        "--no-break-on-exception",
        "--break",
        "debug.robot:4",
        "debug.robot",
    )

    assert result.exit_code == 0, result.output
    assert "* breakpoint  BuiltIn.Log  (debug.robot:4)" in result.stdout


def test_what_the_wrapper_writes_comes_with_the_next_answer(started: List[str], wrapper_project: Path) -> None:
    session_id = _started(_start(started, "repl"))
    (wrapper_project / "go").touch()
    _wait_for_file(wrapper_project / "wrote")

    result = _robotcode("session", "send", session_id, "Log To Console    hello")

    assert result.stdout.startswith("line from the wrapper\n"), result.stdout
    assert "hello" in result.stdout


@pytest.mark.skipif(sys.platform != "win32", reason="`cmd` runs only on Windows")
def test_a_session_starts_under_a_wrapper_that_passes_its_handles_on(started: List[str], wrapper_project: Path) -> None:
    (wrapper_project / "robot.toml").write_text('wrapper = ["cmd", "/c"]\n', encoding="utf-8")

    result = _start(started, "repl")

    assert result.exit_code == 0, result.output
    assert "hello" in _robotcode("session", "send", _started(result), "Log To Console    hello").stdout


# ---------------------------------------------------------------------------
# Counterparts on Windows of tests that run only elsewhere
# ---------------------------------------------------------------------------


def test_the_files_of_a_session_whose_process_was_ended_from_outside_are_removed(started: List[str]) -> None:
    session_id = _started(_start(started, "repl"))
    pid = read_entry(session_id).pid  # type: ignore[union-attr]

    # At once, without a handler: on Windows, `os.kill` ends the process as TerminateProcess does.
    if sys.platform == "win32":
        os.kill(pid, signal.SIGTERM)
    else:
        os.kill(pid, signal.SIGKILL)

    assert _process_ends(pid)
    # Windows removes the pipe of an ended process a moment after its exit code is set, and the session counts as
    # open until then.
    deadline = time.monotonic() + 10
    while session_id in _robotcode("session", "list").stdout:
        assert time.monotonic() < deadline, "the session is still listed"
        time.sleep(0.05)
    assert list(sessions_dir().glob(f"{session_id}*")) == []


@pytest.mark.parametrize(
    ("error", "gone"),
    [(FileNotFoundError, True), (ConnectionRefusedError, True), (PermissionError, False), (TimeoutError, False)],
)
def test_only_a_channel_that_nothing_listens_on_counts_as_gone(
    error: type, gone: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: Any) -> None:
        raise error()

    # As a sandbox can refuse the connection to a channel that is open.
    if sys.platform == "win32":
        monkeypatch.setattr(_winapi, "WaitNamedPipe", fail)
    else:
        monkeypatch.setattr(socket.socket, "connect", fail)

    assert _session._channel_gone(_session._address("repl-0123abcd")) is gone


@pytest.mark.skipif(sys.platform != "win32", reason="takes the name of a named pipe")
def test_start_says_why_where_the_named_pipe_of_the_session_is_taken(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only on Windows: the mark tells pytest, this check tells mypy.
    if sys.platform == "win32":
        session_id = "repl-0badc0de"
        monkeypatch.setattr(session_cli, "new_session_id", lambda kind: session_id)
        pipe = _winapi.CreateNamedPipe(
            _session._address(session_id),
            _winapi.PIPE_ACCESS_DUPLEX | _winapi.FILE_FLAG_FIRST_PIPE_INSTANCE,
            _winapi.PIPE_TYPE_MESSAGE | _winapi.PIPE_READMODE_MESSAGE | _winapi.PIPE_WAIT,
            _winapi.PIPE_UNLIMITED_INSTANCES,
            8192,
            8192,
            _winapi.NMPWAIT_WAIT_FOREVER,
            _winapi.NULL,
        )
        try:
            result = _robotcode("session", "start", "repl")
        finally:
            _winapi.CloseHandle(pipe)

        assert result.exit_code == 252, result.output
        assert "[ ERROR ] Can't open the channel of the session at " in result.output
        assert "Traceback" not in result.output
