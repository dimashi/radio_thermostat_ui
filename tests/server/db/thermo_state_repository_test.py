from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server.db.thermo_state_repository import (
    DOCUMENT_ID,
    ThermoStateRepository,
)
from server.state_dto import StateDTO, TimeInfo


def make_repository():
    client = Mock()
    collection = Mock()
    document = Mock()
    collection.document.return_value = document
    client.collection.return_value = collection
    repository = ThermoStateRepository(firestore_client=client)
    return repository, client, collection, document


def make_state() -> StateDTO:
    time_info = TimeInfo(day="Mon", hour=12, minute=0)
    return StateDTO(
        temp=68.0,
        tmode=1,
        fmode=0,
        override=0,
        hold=0,
        t_heat=68.0,
        tstate=0,
        fstate=0,
        t_type_post=1,
        time=time_info,
        server_time=time_info,
        time_status="in sync",
    )


@pytest.mark.asyncio
async def test_get_current_state_reads_and_validates_document():
    repository, client, collection, document = make_repository()
    state = make_state()
    document.get = AsyncMock(
        return_value=SimpleNamespace(
            exists=True,
            to_dict=lambda: state.model_dump(mode="json"),
        )
    )

    result = await repository.get_current_state()

    assert result == state
    client.collection.assert_called_once_with("thermo.current_state")
    collection.document.assert_called_once_with(DOCUMENT_ID)
    document.get.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_current_state_returns_none_when_document_is_missing():
    repository, _, _, document = make_repository()
    document.get = AsyncMock(return_value=SimpleNamespace(exists=False))

    result = await repository.get_current_state()

    assert result is None


@pytest.mark.asyncio
async def test_set_current_state_writes_serialized_state():
    repository, _, collection, document = make_repository()
    document.set = AsyncMock()
    state = make_state()

    await repository.set_current_state(state)

    collection.document.assert_called_once_with(DOCUMENT_ID)
    document.set.assert_awaited_once_with(state.model_dump(mode="json"))
