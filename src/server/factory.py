import asyncio
import importlib
import logging
from threading import RLock
from typing import TypeVar, cast

from fastapi import APIRouter, FastAPI, Request

from config.settings import Settings

T = TypeVar("T")

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


class Factory:
    def __init__(
        self,
        settings: Settings | None = None,
    ) -> None:
        self.settings = Settings() if settings is None else settings

        self.routes = self.settings.routes
        self.router_types = set(self.settings.routes.values())
        for prefix, type_name in self.routes.items():
            if type_name not in self.settings.instances:
                raise ValueError(
                    f"Route prefix '{prefix}' refers to unknown router type "
                    f"'{type_name}'"
                )

        self._instances: dict[str, object] = {"Settings": self.settings}
        self._creating_instances: set[str] = set()
        self._instance_lock = RLock()
        self._loaded_router_types: set[str] = set()
        self._lock = asyncio.Lock()

    def _create_router(self, type_name: str) -> APIRouter:
        definition = self.settings.instances[type_name]
        if definition.variable is None:
            raise ValueError(f"Router type '{type_name}' has no module variable")

        module = importlib.import_module(definition.module)
        router = getattr(module, definition.variable)

        if not isinstance(router, APIRouter):
            raise TypeError(
                f"Router type '{type_name}' must resolve to an APIRouter instance"
            )
        logger.info("Created router instance of type %s", type_name)
        return router
    

    def create_instance(self, instance_type: type[T] | str) -> T:
        type_name = (
            instance_type if isinstance(instance_type, str) else instance_type.__name__
        )
        instance = self._instances.get(type_name)
        if instance is not None:
            return cast(T, instance)

        with self._instance_lock:
            return cast(T, self._create_instance(type_name))


    def _create_instance(self, type_name: str) -> object:
        instance = self._instances.get(type_name)
        if instance is not None:
            return instance
        
        if type_name in self._creating_instances:
            raise ValueError(f"Circular dependency while creating '{type_name}'")

        definition = self.settings.instances.get(type_name)
        if definition is None:
            raise ValueError(f"No instance configuration found for '{type_name}'")
        if definition.variable is not None:
            raise ValueError(
                f"Instance type '{type_name}' is configured as a module variable"
            )

        module = importlib.import_module(definition.module)
        implementation = getattr(module, definition.type)
        if not isinstance(implementation, type):
            raise TypeError(
                f"{definition.module}.{definition.type} must be a class"
            )

        self._creating_instances.add(type_name)
        try:
            dependencies = {
                parameter: self._resolve_dependency(dependency_type)
                for parameter, dependency_type in definition.dependencies.items()
            }
            instance = implementation(**dependencies)
        finally:
            self._creating_instances.remove(type_name)

        logger.info("Created instance of type %s", type_name)
        self._instances[type_name] = instance
        return instance

    def _resolve_dependency(self, dependency_type: str) -> object:
        settings_prefix = "Settings."
        if dependency_type.startswith(settings_prefix):
            setting_name = dependency_type.removeprefix(settings_prefix)
            if not setting_name or not hasattr(self.settings, setting_name):
                raise ValueError(
                    f"Unknown settings dependency '{dependency_type}'"
                )
            return getattr(self.settings, setting_name)
        return self.create_instance(dependency_type)

    async def aclose(self) -> None:
        for instance in self._instances.values():
            close = getattr(instance, "aclose", None)
            if close is not None:
                logger.info("Closing instance %s", type(instance).__name__)
                await close()
        self._instances.clear()

    async def ensure_router_added(self, app: FastAPI, request: Request) -> None:
        if not self.routes:
            return

        if len(self.router_types) == len(self._loaded_router_types):
            # all routers are created, nothing else to add
            return

        route_prefix = request.url.path[:4]
        type_name = self.routes.get(route_prefix)
        if type_name is None:
            logger.warning("Router type not found, request %s", request.url.path)
            return

        if type_name in self._loaded_router_types:
            return

        async with self._lock:
            if type_name in self._loaded_router_types:
                return

            instance = self._instances.get(type_name)
            if instance is None:
                instance = self._create_router(type_name)
                self._instances[type_name] = instance
            elif not isinstance(instance, APIRouter):
                raise TypeError(
                    f"Router type '{type_name}' must resolve to an APIRouter instance"
                )
            app.include_router(instance)
            self._loaded_router_types.add(type_name)
            logger.info("Router added: %s by request %s", type_name, request.url.path)
