import dataclasses
import time
import traceback
from typing import List, Union, cast

import pytest
import yaml

from robotcode.core.lsp.types import Location, SymbolInformation, WorkspaceSymbol
from robotcode.core.uri import Uri
from robotcode.language_server.robotframework.protocol import (
    RobotLanguageServerProtocol,
)
from robotcode.robot.language_definitions import ROBOT_LANGUAGE_IDS

from .pytest_regtestex import RegTestFixtureEx


def _wait_until_every_document_is_analyzed(protocol: RobotLanguageServerProtocol) -> None:
    """Workspace symbols come only from documents whose namespace is analyzed."""
    deadline = time.monotonic() + 60
    while True:
        missing = [
            document.uri
            for document in protocol.documents.documents
            if document.language_id in ROBOT_LANGUAGE_IDS
            and protocol.documents_cache.get_only_initialized_namespace(document) is None
        ]
        if not missing:
            return
        if time.monotonic() >= deadline:
            pytest.fail("documents without an analyzed namespace:\n" + "\n".join(_state(protocol, u) for u in missing))
        time.sleep(0.1)


def _state(protocol: RobotLanguageServerProtocol, uri: Uri) -> str:
    """What the language server knows about a document it has not analyzed, to find out why."""
    document = protocol.documents.get(uri)
    if document is None:
        return f"{uri}: no longer a document"
    with protocol.diagnostics.get_diagnostics_data(document) as data:
        state = f"version={document.version} data.version={data.version} force={data.force} marks={data.marks}"
    try:
        protocol.documents_cache.get_namespace(document)
        analysis = "analyzed on request"
    except BaseException:
        analysis = "analysis on request failed:\n" + traceback.format_exc()
    return f"{uri}: {state}, {analysis}"


@pytest.mark.parametrize(
    ("query"),
    ["", "first", "as"],
)
@pytest.mark.usefixtures("protocol")
def test(
    regtest: RegTestFixtureEx,
    protocol: RobotLanguageServerProtocol,
    query: str,
) -> None:
    _wait_until_every_document_is_analyzed(protocol)

    result = protocol.robot_workspace_symbols.collect(protocol.robot_workspace_symbols, query=query)

    assert result is not None

    regtest.write(
        yaml.dump(
            {
                "result": [
                    dataclasses.replace(
                        v,
                        location=cast(
                            Location,
                            dataclasses.replace(v.location, uri=Uri(v.location.uri).to_path().name),
                        ),
                    )
                    for v in cast(
                        "Union[List[WorkspaceSymbol], List[SymbolInformation]]",
                        sorted(result, key=lambda v: (str(v.container_name), str(v.location.uri), v.name)),
                    )
                ],
            }
        )
    )
