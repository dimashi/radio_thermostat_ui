from ..db.current_schedule_repository import CurrentScheduleRepository
from ..db.thermo_state_repository import ThermoStateRepository
from ..interfaces import ThermoServiceInterface
from ..schedule_dto import ScheduleData
from ..state_dto import StateDTO, TimeInfo


class CloudThermoService(ThermoServiceInterface):
    def __init__(
        self,
        state_repo: ThermoStateRepository,
        schedule_repo: CurrentScheduleRepository,
    ):
        self.state_repo = state_repo
        self.schedule_repo = schedule_repo

    async def get_state(self) -> StateDTO:
        state = await self.state_repo.get_current_state()
        if state is None:
            raise LookupError("Current thermostat state is not available")
        return state

    async def get_thermostat_schedule(self) -> ScheduleData:
        schedule = await self.schedule_repo.get_current_schedule()
        if schedule is None:
            raise LookupError("Current thermostat schedule is not available")
        return schedule

    async def update_thermostat_schedule(
        self,
        schedule_data: ScheduleData,
    ) -> dict[str, bool]:
        await self.schedule_repo.set_current_schedule(schedule_data)
        return {"success": True}

    async def set_time(self, time_info: TimeInfo) -> None:
        raise NotImplementedError("CloudThermoService cannot set thermostat time")

    async def set_current_time(self) -> None:
        raise NotImplementedError("CloudThermoService cannot set thermostat time")

        