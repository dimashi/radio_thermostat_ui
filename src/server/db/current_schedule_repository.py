from google.cloud import firestore

from ..schedule_dto import ScheduleData

DOCUMENT_ID = "current_schedule"


class CurrentScheduleRepository:

    def __init__(self, firestore_client: firestore.AsyncClient):
        self._schedule_collection = firestore_client.collection("thermo.current_schedule")
        

    async def get_current_schedule(self) -> ScheduleData | None:
        
        document = await self._schedule_collection.document(DOCUMENT_ID).get()
        if not document.exists:
            return None
        return ScheduleData.model_validate(document.to_dict())
    

    async def set_current_schedule(self, schedule: ScheduleData) -> None:
        schedule_data = schedule.model_dump(mode="json")
        await self._schedule_collection.document(DOCUMENT_ID).set(schedule_data)
