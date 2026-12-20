from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server.db.current_schedule_repository import (
    DOCUMENT_ID,
    CurrentScheduleRepository,
)
from server.schedule_dto import ScheduleData, TimeSlot


def make_repository():
    client = Mock()
    collection = Mock()
    document = Mock()
    collection.document.return_value = document
    client.collection.return_value = collection
    repository = CurrentScheduleRepository(firestore_client=client)
    return repository, client, collection, document


@pytest.mark.asyncio
async def test_get_current_schedule_reads_and_validates_document():
    repository, client, collection, document = make_repository()
    schedule = ScheduleData(Mon=[TimeSlot(time="07:30", temp=72.0)])
    document.get = AsyncMock(
        return_value=SimpleNamespace(
            exists=True,
            to_dict=lambda: schedule.model_dump(mode="json"),
        )
    )

    result = await repository.get_current_schedule()

    assert result == schedule
    client.collection.assert_called_once_with("thermo.current_schedule")
    collection.document.assert_called_once_with(DOCUMENT_ID)
    document.get.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_current_schedule_returns_none_when_document_is_missing():
    repository, _, _, document = make_repository()
    document.get = AsyncMock(return_value=SimpleNamespace(exists=False))

    result = await repository.get_current_schedule()

    assert result is None


@pytest.mark.asyncio
async def test_set_current_schedule_writes_serialized_schedule():
    repository, _, collection, document = make_repository()
    document.set = AsyncMock()
    schedule = ScheduleData(Mon=[TimeSlot(time="07:30", temp=72.0)])

    await repository.set_current_schedule(schedule)

    collection.document.assert_called_once_with(DOCUMENT_ID)
    document.set.assert_awaited_once_with(schedule.model_dump(mode="json"))
