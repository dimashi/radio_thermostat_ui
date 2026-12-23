from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from config.settings import Settings
from server import api_routes
from server.interfaces import SavedScheduleRepositoryInterface, ThermoServiceInterface
from server.schedule_dto import ScheduleData, TimeSlot
from server.state_dto import StateDTO, TimeInfo


def test_get_config_name_returns_config_filename(monkeypatch):
    monkeypatch.setitem(
        Settings.model_config,
        "toml_file",
        "/app/config/custom.toml",
    )
    app = FastAPI()
    app.include_router(api_routes.apiRouter)

    with TestClient(app) as client:
        response = client.get("/api/config_name")

    assert response.status_code == 200
    assert response.json() == "custom.toml"


@pytest.mark.asyncio
async def test_get_schedule_delegates_to_thermostat_service(monkeypatch):
    schedule = ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])
    mock_service = AsyncMock(spec=ThermoServiceInterface)
    mock_service.get_thermostat_schedule.return_value = schedule

    result = await api_routes.get_schedule(mock_service)

    assert result is schedule
    mock_service.get_thermostat_schedule.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_saved_schedules_delegates_to_saved_schedule_repository():
    schedules = {"weekday": ScheduleData(Mon=[TimeSlot(time="06:00", temp=68.0)])}
    mock_service = AsyncMock(spec=SavedScheduleRepositoryInterface)
    mock_service.get_saved_schedules.return_value = schedules
    result = await api_routes.get_saved_schedules(mock_service)

    assert result is schedules
    mock_service.get_saved_schedules.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_update_schedule_delegates_to_thermostat_service(monkeypatch):
    schedule = ScheduleData(Tue=[TimeSlot(time="07:30", temp=70.0)])
    mock_service = AsyncMock(spec=ThermoServiceInterface)
    mock_service.update_thermostat_schedule.return_value = {"success": True}

    result = await api_routes.update_schedule(schedule, mock_service)

    assert result == {"success": True}
    mock_service.update_thermostat_schedule.assert_awaited_once_with(schedule)


@pytest.mark.asyncio
async def test_save_schedule_delegates_to_saved_schedule_repository():
    schedule = ScheduleData(Tue=[TimeSlot(time="07:30", temp=70.0)])
    mock_service = AsyncMock(spec=SavedScheduleRepositoryInterface)
    mock_service.save_thermostat_schedule.return_value = {"success": True}
    result = await api_routes.save_schedule(schedule, "weekday", mock_service)

    assert result == {"success": True}
    mock_service.save_thermostat_schedule.assert_awaited_once_with(
        schedule,
        "weekday",
    )


@pytest.mark.asyncio
async def test_get_state_delegates_to_thermostat_service(monkeypatch):
    time_info = TimeInfo(day="Mon", hour=14, minute=30)
    state = StateDTO(
        temp=72.5,
        tmode=1,
        fmode=0,
        override=0,
        hold=0,
        t_heat=70.0,
        tstate=0,
        fstate=0,
        t_type_post=1,
        time=time_info,
        server_time=time_info,
        time_status="in sync",
    )
    mock_service = AsyncMock(spec=ThermoServiceInterface)
    mock_service.get_state.return_value = state

    result = await api_routes.get_state(mock_service)

    assert result is state
    mock_service.get_state.assert_awaited_once_with()


def test_get_thermo_service_uses_factory_from_request_app_state():
    app = FastAPI()
    factory = Mock()
    service = Mock(spec=ThermoServiceInterface)
    factory.create_instance.return_value = service
    app.state.factory = factory
    request = Request({"type": "http", "app": app})

    assert api_routes.get_thermo_service(request) is service
    factory.create_instance.assert_called_once_with(ThermoServiceInterface)
