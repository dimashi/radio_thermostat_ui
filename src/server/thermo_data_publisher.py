from typing import Any

from google.cloud import firestore

from .interfaces import ThermoDataPublisherInterface
from .schedule_dto import ScheduleData
from .state_dto import StateDTO


class ThermoDataPublisher(ThermoDataPublisherInterface):
    def __init__(self, firestore_client: firestore.AsyncClient ):
        self.firestore_client = firestore_client
        self._state_collection = firestore_client.collection("thermo.current_state")
        self._schedule_collection = firestore_client.collection("thermo.current_schedule")
        self._state: dict[str, Any] | None = None
        self._schedule: dict[str, Any] | None = None

    async def publish(self, thermo_data: StateDTO | ScheduleData | None) -> None:
        if thermo_data is None:
            return

        publish_data = thermo_data.model_dump(mode="json")
        if isinstance(thermo_data, ScheduleData):
            document_id = "current_schedule"
            collection = self._schedule_collection
            old_data = self._schedule
        else:
            document_id = "current_state"
            collection = self._state_collection
            old_data = self._state
            publish_data.update(
                time=None,
                server_time=None,
                time_status=None,
            )

        if publish_data == old_data: # dicts are compared by value
            return  # No change, do not publish

        await collection.document(document_id).set(publish_data)
        if isinstance(thermo_data, ScheduleData):
            self._schedule = publish_data
        else:
            self._state = publish_data
