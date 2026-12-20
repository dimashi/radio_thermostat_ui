from unittest.mock import AsyncMock

import pytest

from server.cloud.cloud_thermo_service import CloudThermoService
from server.db.current_schedule_repository import CurrentScheduleRepository
from server.db.thermo_state_repository import ThermoStateRepository
from server.interfaces import ThermoServiceInterface
from server.schedule_dto import ScheduleData, TimeSlot
from server.state_dto import StateDTO, TimeInfo


def make_service():
    state_repo = AsyncMock(spec=ThermoStateRepository)
    schedule_repo = AsyncMock(spec=CurrentScheduleRepository)
    service = CloudThermoService(
        state_repo=state_repo,
        schedule_repo=schedule_repo,
    )
    return service, state_repo, schedule_repo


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


def test_cloud_service_implements_thermo_service_interface():
    service, _, _ = make_service()

    assert isinstance(service, ThermoServiceInterface)


@pytest.mark.asyncio
async def test_get_state_reads_from_repository():
    service, state_repo, _ = make_service()
    state = make_state()
    state_repo.get_current_state.return_value = state

    result = await service.get_state()

    assert result is state
    state_repo.get_current_state.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_state_raises_when_repository_has_no_state():
    service, state_repo, _ = make_service()
    state_repo.get_current_state.return_value = None

    with pytest.raises(LookupError, match="state is not available"):
        await service.get_state()


@pytest.mark.asyncio
async def test_get_thermostat_schedule_reads_from_repository():
    service, _, schedule_repo = make_service()
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])
    schedule_repo.get_current_schedule.return_value = schedule

    result = await service.get_thermostat_schedule()

    assert result is schedule
    schedule_repo.get_current_schedule.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_thermostat_schedule_raises_when_repository_has_no_schedule():
    service, _, schedule_repo = make_service()
    schedule_repo.get_current_schedule.return_value = None

    with pytest.raises(LookupError, match="schedule is not available"):
        await service.get_thermostat_schedule()


@pytest.mark.asyncio
async def test_update_thermostat_schedule_persists_schedule():
    service, _, schedule_repo = make_service()
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])

    result = await service.update_thermostat_schedule(schedule)

    assert result == {"success": True}
    schedule_repo.set_current_schedule.assert_awaited_once_with(schedule)


@pytest.mark.asyncio
async def test_time_setting_is_not_supported():
    service, _, _ = make_service()
    time_info = TimeInfo(day="Mon", hour=12, minute=0)

    with pytest.raises(NotImplementedError, match="cannot set thermostat time"):
        await service.set_time(time_info)

    with pytest.raises(NotImplementedError, match="cannot set thermostat time"):
        await service.set_current_time()
