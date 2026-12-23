from unittest.mock import AsyncMock, Mock

import pytest

from server.local.thermo_data_publisher import ThermoDataPublisher
from server.schedule_dto import ScheduleData, TimeSlot
from server.state_dto import StateDTO, TimeInfo


def make_publisher():
    state_repo = Mock()
    state_repo.set_current_state = AsyncMock()
    schedule_repo = Mock()
    schedule_repo.set_current_schedule = AsyncMock()
    return (
        ThermoDataPublisher(state_repo, schedule_repo),
        state_repo,
        schedule_repo,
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
        state_repo,
        schedule_repo,
    ) = make_publisher()
    state = make_state()
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])

    await publisher.publish(state)
    await publisher.publish(schedule)

    state_repo.set_current_state.assert_awaited_once()
    published_state = state_repo.set_current_state.await_args.args[0]
    assert published_state.model_dump(mode="json") == {
        **state.model_dump(mode="json"),
        "time": None,
        "server_time": None,
        "time_status": None,
    }
    assert state.time is not None
    assert state.server_time is not None
    assert state.time_status == "in sync"
    schedule_repo.set_current_schedule.assert_awaited_once_with(schedule)


@pytest.mark.asyncio
async def test_publish_skips_unchanged_data():
    publisher, state_repo, schedule_repo = make_publisher()
    state = make_state()
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])

    await publisher.publish(state)
    await publisher.publish(schedule)
    await publisher.publish(state.model_copy(deep=True))
    await publisher.publish(schedule.model_copy(deep=True))

    state_repo.set_current_state.assert_awaited_once()
    schedule_repo.set_current_schedule.assert_awaited_once()


@pytest.mark.asyncio
async def test_publish_ignores_state_time_fields_when_checking_for_changes():
    publisher, state_repo, _ = make_publisher()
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

    state_repo.set_current_state.assert_awaited_once()


@pytest.mark.asyncio
async def test_publish_none_does_not_write():
    publisher, state_repo, schedule_repo = make_publisher()

    await publisher.publish(None)

    state_repo.set_current_state.assert_not_awaited()
    schedule_repo.set_current_schedule.assert_not_awaited()
