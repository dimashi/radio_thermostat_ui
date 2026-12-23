from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from config.settings import Settings
from server.interfaces import SavedScheduleRepositoryInterface, ThermoServiceInterface
from server.schedule_dto import ScheduleData

apiRouter = APIRouter(
    prefix="/api",
    tags=["Thermostate API"]
)


def get_thermo_service(request: Request) -> ThermoServiceInterface:
    return request.app.state.factory.create_instance(ThermoServiceInterface)

def get_saved_schedule_repo(request: Request) -> SavedScheduleRepositoryInterface:
    return request.app.state.factory.create_instance(SavedScheduleRepositoryInterface)


@apiRouter.get("/config_name")
async def get_config_name() -> str:
    return Path(Settings.model_config["toml_file"]).name


@apiRouter.get("/schedule")
async def get_schedule(
    thermo_service: Annotated[
        ThermoServiceInterface, Depends(get_thermo_service)
    ],
):
    return await thermo_service.get_thermostat_schedule()


@apiRouter.get("/saved_schedules")
async def get_saved_schedules(
    saved_schedule_repo: Annotated[
        SavedScheduleRepositoryInterface, Depends(get_saved_schedule_repo)
    ]
):
    return await saved_schedule_repo.get_saved_schedules()


@apiRouter.put("/schedule")
async def update_schedule(
    schedule: ScheduleData,
    thermo_service: Annotated[
        ThermoServiceInterface, Depends(get_thermo_service)
    ],
):
    return await thermo_service.update_thermostat_schedule(schedule)


@apiRouter.put("/schedule/{schedule_name}")
async def save_schedule(
    schedule: ScheduleData,
    schedule_name: str,
    saved_schedule_repo: Annotated[
        SavedScheduleRepositoryInterface, Depends(get_saved_schedule_repo)
    ]
):
    return await saved_schedule_repo.save_thermostat_schedule(schedule, schedule_name)


@apiRouter.get("/state")
async def get_state(
    thermo_service: Annotated[
        ThermoServiceInterface, Depends(get_thermo_service)
    ],
):
    return await thermo_service.get_state()


