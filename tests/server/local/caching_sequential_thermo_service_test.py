import asyncio
import logging
from unittest.mock import AsyncMock

import pytest

from config.settings import Settings
from server.interfaces import ThermoServiceInterface
from server.local.caching_sequential_thermo_service import (
    CachingSequentialThermoService,
)
from server.schedule_dto import ScheduleData, TimeSlot
from server.state_dto import StateDTO, TimeInfo


def make_caching_service(server, cache_ttl_seconds=60):
    settings = Settings.model_construct(cache_ttl_seconds=cache_ttl_seconds)
    return CachingSequentialThermoService(server, settings)


def make_state(temp: float) -> StateDTO:
    time_info = TimeInfo(day="Mon", hour=12, minute=0)
    return StateDTO(
        temp=temp,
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
async def test_schedule_reads_are_cached():
    server = AsyncMock(spec=ThermoServiceInterface)
    server.get_thermostat_schedule.return_value = ScheduleData(
        Mon=[TimeSlot(time="06:00", temp=68.0)]
    )
    caching_server = make_caching_service(server)
    assert caching_server._refresh_task is None

    first_read = await caching_server.get_thermostat_schedule()
    second_read = await caching_server.get_thermostat_schedule()

    assert caching_server._refresh_task is not None
    assert first_read == second_read
    assert second_read.Mon == [TimeSlot(time="06:00", temp=68.0)]
    server.get_thermostat_schedule.assert_awaited_once()
    await caching_server.aclose()


@pytest.mark.asyncio
async def test_successful_schedule_update_refreshes_cache():
    server = AsyncMock(spec=ThermoServiceInterface)
    server.update_thermostat_schedule.return_value = {"success": True}
    updated_schedule = ScheduleData(
        Tue=[TimeSlot(time="07:30", temp=70.0)]
    )
    caching_server = make_caching_service(server)

    result = await caching_server.update_thermostat_schedule(updated_schedule)
    cached_schedule = await caching_server.get_thermostat_schedule()

    assert result == {"success": True}
    assert cached_schedule == updated_schedule
    server.update_thermostat_schedule.assert_awaited_once_with(updated_schedule)
    server.get_thermostat_schedule.assert_not_awaited()
    await caching_server.aclose()


@pytest.mark.asyncio
async def test_server_operations_are_serialized():
    server = AsyncMock(spec=ThermoServiceInterface)
    first_call_started = asyncio.Event()
    release_first_call = asyncio.Event()
    active_calls = 0
    max_active_calls = 0

    async def set_time(_time_info):
        nonlocal active_calls, max_active_calls
        active_calls += 1
        max_active_calls = max(max_active_calls, active_calls)
        if active_calls == 1:
            first_call_started.set()
            await release_first_call.wait()
        active_calls -= 1

    server.set_time.side_effect = set_time
    caching_server = make_caching_service(server)
    time_info = TimeInfo(day="Mon", hour=12, minute=0)

    first_task = asyncio.create_task(caching_server.set_time(time_info))
    await first_call_started.wait()
    second_task = asyncio.create_task(caching_server.set_time(time_info))
    await asyncio.sleep(0)

    assert max_active_calls == 1
    release_first_call.set()
    await asyncio.gather(first_task, second_task)

    assert max_active_calls == 1
    assert server.set_time.await_count == 2
    await caching_server.aclose()


@pytest.mark.asyncio
async def test_background_refresh_updates_schedule_and_state_cache():
    server = AsyncMock(spec=ThermoServiceInterface)
    schedules = [
        ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)]),
        ScheduleData(Mon=[TimeSlot(time="07:00", temp=70.0)]),
    ]
    schedule_refreshed = asyncio.Event()
    schedule_calls = 0

    async def return_schedule():
        nonlocal schedule_calls
        schedule_calls += 1
        if schedule_calls == 2:
            schedule_refreshed.set()
        return schedules[min(schedule_calls - 1, 1)]

    server.get_thermostat_schedule.side_effect = return_schedule
    states = [make_state(68.0), make_state(70.0)]
    state_refreshed = asyncio.Event()
    state_calls = 0

    async def mark_second_refresh():
        nonlocal state_calls
        state_calls += 1
        if state_calls == 2:
            state_refreshed.set()
        return states[min(state_calls - 1, 1)]

    server.get_state.side_effect = mark_second_refresh
    caching_server = make_caching_service(server, cache_ttl_seconds=0.01)

    await caching_server.get_state()
    try:
        await asyncio.wait_for(
            asyncio.gather(schedule_refreshed.wait(), state_refreshed.wait()),
            timeout=1.0,
        )
        await asyncio.sleep(0)
        schedule = await caching_server.get_thermostat_schedule()
        state = await caching_server.get_state()
    finally:
        await caching_server.aclose()

    assert schedule.Mon == [TimeSlot(time="07:00", temp=70.0)]
    assert state.temp == 70.0
    assert server.get_thermostat_schedule.await_count == 2
    assert server.get_state.await_count == 2


@pytest.mark.asyncio
async def test_stopping_refresh_during_sleep_logs_cancellation(caplog):
    server = AsyncMock(spec=ThermoServiceInterface)
    refresh_started = asyncio.Event()

    async def get_schedule():
        refresh_started.set()
        return ScheduleData()

    server.get_thermostat_schedule.side_effect = get_schedule

    async def get_state():
        return make_state(68.0)

    server.get_state.side_effect = get_state
    caching_server = make_caching_service(server)
    caplog.set_level(
        logging.INFO,
        logger="server.local.caching_sequential_thermo_service",
    )

    await caching_server.get_state()
    await refresh_started.wait()
    await caching_server.aclose()

    assert "Background refresh task cancelled" in caplog.text