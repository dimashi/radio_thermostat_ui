from typing import Any

from server.db.current_schedule_repository import CurrentScheduleRepository
from server.db.thermo_state_repository import ThermoStateRepository

from ..interfaces import ThermoDataPublisherInterface
from ..schedule_dto import ScheduleData
from ..state_dto import StateDTO


class ThermoDataPublisher(ThermoDataPublisherInterface):
    def __init__(self, state_repo: ThermoStateRepository, schedule_repo: CurrentScheduleRepository):
        self._state_repo = state_repo
        self._schedule_repo = schedule_repo
        self._state: dict[str, Any] | None = None
        self._schedule: dict[str, Any] | None = None

    async def publish(self, thermo_data: StateDTO | ScheduleData | None) -> None:
        if thermo_data is None:
            return

        publish_data = thermo_data.model_dump(mode="json")
        if isinstance(thermo_data, ScheduleData):
            old_data = self._schedule
        else:
            thermo_data = thermo_data.model_copy(
                update={
                    "time": None,
                    "server_time": None,
                    "time_status": None,
                }
            )
            publish_data = thermo_data.model_dump(mode="json")
            old_data = self._state

        if publish_data == old_data: # dicts are compared by value
            return  # No change, do not publish

        if isinstance(thermo_data, ScheduleData):
            await self._schedule_repo.set_current_schedule(thermo_data)
            self._schedule = publish_data
        else:
            await self._state_repo.set_current_state(thermo_data)
            self._state = publish_data
