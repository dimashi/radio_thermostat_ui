from google.cloud import firestore

from ..state_dto import StateDTO

DOCUMENT_ID = "current_state"


class ThermoStateRepository:
    
    def __init__(self, firestore_client: firestore.AsyncClient):
        self._state_collection = firestore_client.collection("thermo.current_state")
        

    async def get_current_state(self) -> StateDTO | None:
        document = await self._state_collection.document(DOCUMENT_ID).get()
        if not document.exists:
            return None
        return StateDTO.model_validate(document.to_dict())
        
    
    async def set_current_state(self, state: StateDTO) -> None:
        state_data = state.model_dump(mode="json")
        await self._state_collection.document(DOCUMENT_ID).set(state_data)
    