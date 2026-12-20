import asyncio
import datetime
import logging
from pathlib import Path

from config.settings import Settings
from thermostat.radio_thermo_api_client import RadioThermoApiClient

from ..interfaces import ThermoDataPublisherInterface, ThermoServiceInterface
from ..schedule_dto import ScheduleData
from ..state_dto import TimeInfo
from .dto_converter import DtoConverter

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

SAVED_SCHEDULES_DIR = Path(__file__).resolve().parents[3] / "saved_schedules"


class ThermoService(ThermoServiceInterface):
    def __init__(
        self,
        settings: Settings,
        publisher: ThermoDataPublisherInterface | None = None,
    ):
        self.thermostat = RadioThermoApiClient(settings)
        self.publisher = publisher


    async def get_thermostat_schedule(self):
        program = await self.thermostat.get_heating_program()
        dto = DtoConverter.thermostat_program_to_schedule(program)
        if self.publisher:
            await self.publisher.publish(dto)
        return dto


    async def update_thermostat_schedule(self, schedule_data: ScheduleData):
        thermostat_data = DtoConverter.schedule_to_thermostat_program(schedule_data)
        if self.publisher:
            await self.publisher.publish(schedule_data)
        return await self.thermostat.update_heating_program(thermostat_data)

    
    async def set_time(self, time_info: TimeInfo):
        thermostat_time = DtoConverter.server_time_to_thermostat(time_info)
        return await self.thermostat.set_time(thermostat_time)


    async def set_current_time(self):
        time_info = DtoConverter.get_time_info(datetime.now().astimezone())
        thermostat_time = DtoConverter.server_time_to_thermostat(time_info)
        return await self.thermostat.set_time(thermostat_time)


    async def get_state(self):
        state = await self.thermostat.get_state()
        server_dto = DtoConverter.thermostat_state_to_server(state)
        if self.publisher:
            await self.publisher.publish(server_dto)
        
        # If time is out of sync, attempt to sync it in the background
        if (
            server_dto.time_status != "in sync"
            and server_dto.server_time is not None
        ):
            task = asyncio.create_task(self.set_time(server_dto.server_time))
            # Add error callback to log failures
            task.add_done_callback(
                lambda t: logger.warning("Failed to set thermostat time") if t.exception() else None
            )
        return server_dto



