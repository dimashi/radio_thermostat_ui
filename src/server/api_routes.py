from typing import Annotated

from fastapi import APIRouter, Depends, Request

from server.interfaces import SavedScheduleServiceInterface, ThermoServiceInterface
from server.saved_schedule_service import SavedScheduleService
from server.schedule_dto import ScheduleData

apiRouter = APIRouter(
    prefix="/api",
    tags=["Thermostate API"]
)
router = apiRouter

savedScheduleService: SavedScheduleServiceInterface = SavedScheduleService()


def get_thermo_service(request: Request) -> ThermoServiceInterface:
    return request.app.state.factory.create_instance(ThermoServiceInterface)


@router.get("/schedule")
async def get_schedule(
    thermo_service: Annotated[
        ThermoServiceInterface, Depends(get_thermo_service)
    ],
):
    return await thermo_service.get_thermostat_schedule()


@router.get("/saved_schedules")
async def get_saved_schedules():
    return await savedScheduleService.get_saved_schedules()


@router.put("/schedule")
async def update_schedule(
    schedule: ScheduleData,
    thermo_service: Annotated[
        ThermoServiceInterface, Depends(get_thermo_service)
    ],
):
    return await thermo_service.update_thermostat_schedule(schedule)


@router.put("/schedule/{schedule_name}")
async def save_schedule(
    schedule: ScheduleData,
    schedule_name: str
):
    return await savedScheduleService.save_thermostat_schedule(schedule, schedule_name)


@router.get("/state")
async def get_state(
    thermo_service: Annotated[
        ThermoServiceInterface, Depends(get_thermo_service)
    ],
):
    return await thermo_service.get_state()


