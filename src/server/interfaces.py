from abc import ABC, abstractmethod
from typing import Any

from .schedule_dto import ScheduleData
from .state_dto import StateDTO, TimeInfo


class ThermoServiceInterface(ABC):
    @abstractmethod
    async def get_thermostat_schedule(self) -> ScheduleData: ...

    @abstractmethod
    async def update_thermostat_schedule(self, schedule_data: ScheduleData) -> Any: ...

    @abstractmethod
    async def set_time(self, time_info: TimeInfo) -> Any: ...

    @abstractmethod
    async def set_current_time(self) -> Any: ...

    @abstractmethod
    async def get_state(self) -> StateDTO: ...
    

class ThermoDataPublisherInterface(ABC):
    @abstractmethod
    async def publish(self, thermo_data: StateDTO | ScheduleData | None) -> None: ...


class SavedScheduleRepositoryInterface(ABC):
    @abstractmethod
    async def get_saved_schedules(self) -> dict[str, ScheduleData]: ...

    @abstractmethod
    async def save_thermostat_schedule(self, schedule: ScheduleData, schedule_name: str) -> Any: ...
