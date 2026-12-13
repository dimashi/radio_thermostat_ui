import asyncio
import datetime
import json
import logging
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from thermostat.radio_thermo_api_client import RadioThermoApiClient

from .dto_converter import DtoConverter
from .schedule_dto import ScheduleData
from .interfaces import SavedScheduleServiceInterface
from .state_dto import TimeInfo

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

SAVED_SCHEDULES_DIR = Path(__file__).resolve().parents[2] / "saved_schedules"


class SavedScheduleService(SavedScheduleServiceInterface):
    def __init__(self):
        pass


    async def get_saved_schedules(self) -> dict[str, ScheduleData]:
        if not SAVED_SCHEDULES_DIR.exists():
            return {}
        schedules: dict[str, ScheduleData] = {}
        for file_path in SAVED_SCHEDULES_DIR.glob("*.json"):
            try:
                schedule_data = ScheduleData.model_validate(
                    json.loads(file_path.read_text(encoding="utf-8"))
                )
                schedules[file_path.stem] = schedule_data
            except (
                OSError,
                UnicodeDecodeError,
                json.JSONDecodeError,
                ValidationError,
            ) as e:
                logger.error(f"Failed to load saved schedule {file_path}: {e}")
        return schedules


    async def save_thermostat_schedule(self, schedule: ScheduleData, schedule_name: str) -> Any:
        if (
            not schedule_name
            or schedule_name in {".", ".."}
            or "/" in schedule_name
            or "\\" in schedule_name
        ):
            raise ValueError("schedule_name must be a non-empty filename")

        SAVED_SCHEDULES_DIR.mkdir(parents=True, exist_ok=True)
        schedule_path = SAVED_SCHEDULES_DIR / f"{schedule_name}.json"
        schedule_path.write_text(
            json.dumps(schedule.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )
        return {"success": True}




