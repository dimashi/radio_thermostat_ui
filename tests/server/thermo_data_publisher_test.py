from unittest.mock import AsyncMock, Mock

import pytest

from server.schedule_dto import ScheduleData, TimeSlot
from server.state_dto import StateDTO, TimeInfo
from server.thermo_data_publisher import ThermoDataPublisher


def make_publisher():
    firestore_client = Mock()
    state_collection = Mock()
    state_document = Mock()
    state_document.set = AsyncMock()
    state_collection.document.return_value = state_document
    schedule_collection = Mock()
    schedule_document = Mock()
    schedule_document.set = AsyncMock()
    schedule_collection.document.return_value = schedule_document
    firestore_client.collection.side_effect = [
        state_collection,
        schedule_collection,
    ]
    return (
        ThermoDataPublisher(firestore_client),
        state_collection,
        state_document,
        schedule_collection,
        schedule_document,
    )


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
async def test_publish_writes_state_and_schedule_to_their_documents():
    (
        publisher,
        state_collection,
        state_document,
        schedule_collection,
        schedule_document,
    ) = make_publisher()
    state = make_state()
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])

    await publisher.publish(state)
    await publisher.publish(schedule)

    state_collection.document.assert_called_once_with("current_state")
    expected_state = state.model_dump(mode="json")
    expected_state.update(time=None, server_time=None, time_status=None)
    state_document.set.assert_awaited_once_with(expected_state)
    assert state.time is not None
    assert state.server_time is not None
    assert state.time_status == "in sync"
    schedule_collection.document.assert_called_once_with("current_schedule")
    schedule_document.set.assert_awaited_once_with(schedule.model_dump(mode="json"))


@pytest.mark.asyncio
async def test_publish_skips_unchanged_data():
    publisher, _, state_document, _, schedule_document = make_publisher()
    state = make_state()
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])

    await publisher.publish(state)
    await publisher.publish(schedule)
    await publisher.publish(state.model_copy(deep=True))
    await publisher.publish(schedule.model_copy(deep=True))

    state_document.set.assert_awaited_once()
    schedule_document.set.assert_awaited_once()


@pytest.mark.asyncio
async def test_publish_ignores_state_time_fields_when_checking_for_changes():
    publisher, _, state_document, _, _ = make_publisher()
    initial_state = make_state()
    changed_time_state = initial_state.model_copy(
        update={
            "time": TimeInfo(day="Tue", hour=8, minute=30),
            "server_time": TimeInfo(day="Tue", hour=8, minute=31),
            "time_status": "synchronizing time",
        }
    )

    await publisher.publish(initial_state)
    await publisher.publish(changed_time_state)

    state_document.set.assert_awaited_once()


@pytest.mark.asyncio
async def test_publish_none_does_not_write():
    publisher, state_collection, _, schedule_collection, _ = make_publisher()

    await publisher.publish(None)

    state_collection.document.assert_not_called()
    schedule_collection.document.assert_not_called()
