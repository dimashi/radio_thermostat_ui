import logging

from google.cloud import firestore
from pydantic import ValidationError

from server.interfaces import SavedScheduleRepositoryInterface

from ..schedule_dto import ScheduleData

logger = logging.getLogger(__name__)

COLLECTION_NAME = "thermo.saved_schedules"


class SavedScheduleDbRepository(SavedScheduleRepositoryInterface):
    def __init__(
        self,
        firestore_client: firestore.AsyncClient,
    ) -> None:
        self._collection = firestore_client.collection(COLLECTION_NAME)

    async def get_saved_schedules(self) -> dict[str, ScheduleData]:
        schedules: dict[str, ScheduleData] = {}
        async for snapshot in self._collection.stream():
            try:
                schedules[snapshot.id] = ScheduleData.model_validate(
                    snapshot.to_dict()
                )
            except ValidationError as error:
                logger.error(
                    "Failed to load saved schedule %s: %s",
                    snapshot.id,
                    error,
                )
        return schedules

    async def save_thermostat_schedule(
        self,
        schedule: ScheduleData,
        schedule_name: str,
    ) -> dict[str, bool]:
        if (
            not schedule_name
            or schedule_name in {".", ".."}
            or "/" in schedule_name
            or "\\" in schedule_name
        ):
            raise ValueError("schedule_name must be a non-empty filename")

        schedule_data = schedule.model_dump(mode="json")
        document = self._collection.document(schedule_name)
        await document.set(schedule_data)
        return {"success": True}
