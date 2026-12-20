from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from server.db.saved_schedule_repository import (
    COLLECTION_NAME,
    SavedScheduleDbRepository,
)
from server.schedule_dto import ScheduleData, TimeSlot


def make_repository():
    client = Mock()
    collection = Mock()
    client.collection.return_value = collection
    repository = SavedScheduleDbRepository(firestore_client=client)
    return repository, client, collection


def async_stream(snapshots):
    async def stream():
        for snapshot in snapshots:
            yield snapshot

    return stream()


@pytest.mark.asyncio
async def test_get_saved_schedules_reads_documents_and_skips_invalid_data():
    repository, client, collection = make_repository()
    collection.stream.return_value = async_stream(
        [
            SimpleNamespace(
                id="weekday",
                to_dict=lambda: {"Mon": [{"time": "07:30", "temp": 72.0}]},
            ),
            SimpleNamespace(
                id="invalid",
                to_dict=lambda: {"Mon": [{"time": "07:30"}]},
            ),
        ]
    )

    schedules = await repository.get_saved_schedules()

    assert schedules == {
        "weekday": ScheduleData(Mon=[TimeSlot(time="07:30", temp=72.0)])
    }
    client.collection.assert_called_once_with(COLLECTION_NAME)
    collection.stream.assert_called_once_with()


@pytest.mark.asyncio
async def test_save_thermostat_schedule_writes_document():
    repository, _, collection = make_repository()
    document = Mock()
    document.set = AsyncMock()
    collection.document.return_value = document
    schedule = ScheduleData(Mon=[TimeSlot(time="07:30", temp=72.0)])

    result = await repository.save_thermostat_schedule(schedule, "weekday")

    assert result == {"success": True}
    collection.document.assert_called_once_with("weekday")
    document.set.assert_awaited_once_with(schedule.model_dump(mode="json"))


@pytest.mark.asyncio
async def test_save_thermostat_schedule_rejects_path_components():
    repository, _, collection = make_repository()

    with pytest.raises(ValueError, match="schedule_name"):
        await repository.save_thermostat_schedule(ScheduleData(), "../outside")

    collection.document.assert_not_called()
