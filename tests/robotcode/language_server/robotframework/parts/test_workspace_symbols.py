import dataclasses
import time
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
        assert time.monotonic() < deadline, f"documents without an analyzed namespace: {missing}"
        time.sleep(0.1)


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
