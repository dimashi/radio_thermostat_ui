from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Lock
from time import sleep
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call

import pytest
from fastapi import APIRouter, FastAPI, Request
from fastapi.testclient import TestClient

import server.factory as factory_module
from config.settings import InstanceSettings, Settings
from server.factory import Factory


@pytest.mark.asyncio
@pytest.mark.parametrize("config_name", ["local.toml", "cloud.toml"])
async def test_all_configured_instances_can_be_created(monkeypatch, config_name):
    class FakeAsyncClient:
        def __init__(self, database):
            self.database = database

        def collection(self, _collection_name):
            return Mock()

    firestore_module = factory_module.importlib.import_module(
        "google.cloud.firestore"
    )
    monkeypatch.setattr(firestore_module, "AsyncClient", FakeAsyncClient)
    config_path = Path(__file__).resolve().parents[2] / "src" / "config" / config_name
    monkeypatch.setitem(Settings.model_config, "toml_file", str(config_path))
    factory = Factory()

    created_instances = {}
    for type_name, definition in factory.settings.instances.items():
        if definition.variable is None:
            instance = factory.create_instance(type_name)
        else:
            instance = factory._create_router(type_name)
        assert instance is not None
        created_instances[type_name] = instance

    assert set(created_instances) == set(factory.settings.instances)


def make_settings(routes: dict[str, str]) -> Settings:
    type_names = set(routes.values())
    instances = {
        type_name: InstanceSettings(
            module="test_router_module",
            variable="router",
        )
        for type_name in type_names
    }
    return Settings.model_construct(routes=routes, instances=instances)


def mock_router_module(monkeypatch, router: APIRouter) -> Mock:
    importer = Mock(return_value=SimpleNamespace(router=router))
    monkeypatch.setattr(factory_module.importlib, "import_module", importer)
    return importer


def make_request(path: str) -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": [],
            "client": ("test", 123),
            "server": ("test", 80),
        }
    )


@pytest.mark.asyncio
async def test_empty_router_registry_does_not_add_a_router():
    app = FastAPI()
    factory = Factory(settings=make_settings({}))
    initial_route_count = len(app.routes)

    await factory.ensure_router_added(app, make_request("/api/schedule"))

    assert len(app.routes) == initial_route_count


@pytest.mark.asyncio
async def test_unknown_router_name_is_ignored(monkeypatch):
    importer = mock_router_module(monkeypatch, APIRouter())
    factory = Factory(settings=make_settings({"/api": "apiRouter"}))

    await factory.ensure_router_added(FastAPI(), make_request("/missing"))

    importer.assert_not_called()


@pytest.mark.asyncio
async def test_matching_router_variable_is_cached_within_factory(monkeypatch):
    router = APIRouter(prefix="/api")
    importer = mock_router_module(monkeypatch, router)

    @router.get("/schedule")
    async def get_schedule():
        return {}

    apps = [FastAPI(), FastAPI()]

    for app in apps:
        factory = Factory(settings=make_settings({"/api": "apiRouter"}))
        await factory.ensure_router_added(app, make_request("/api/schedule"))
        await factory.ensure_router_added(app, make_request("/api/state"))
        with TestClient(app) as client:
            response = client.get("/api/schedule")

        assert response.status_code == 200
        assert response.json() == {}

    assert importer.call_count == 2


@pytest.mark.asyncio
async def test_toml_config_loads_module_router_variables_and_reuses_type():
    app = FastAPI()
    factory = Factory()

    assert factory.settings.database_id == "(default)"
    await factory.ensure_router_added(app, make_request("/api/schedule"))
    await factory.ensure_router_added(app, make_request("/"))

    with TestClient(app) as client:
        api_response = client.get("/api/config_name")
        root_response = client.get("/", follow_redirects=False)

    assert api_response.status_code == 200
    assert root_response.status_code == 307

    route_count = len(app.routes)
    await factory.ensure_router_added(app, make_request("/version/123"))

    assert len(app.routes) == route_count


@pytest.mark.asyncio
async def test_unmatched_path_does_not_load_root_router(monkeypatch):
    importer = mock_router_module(monkeypatch, APIRouter())
    factory = Factory(settings=make_settings({"/": "webRouter"}))
    app = FastAPI()

    await factory.ensure_router_added(app, make_request("/favicon.ico"))

    importer.assert_not_called()
    assert len(app.routes) == 4


@pytest.mark.asyncio
async def test_aclose_closes_loaded_router(monkeypatch):
    router = APIRouter()
    router.aclose = AsyncMock()
    mock_router_module(monkeypatch, router)
    factory = Factory(settings=make_settings({"/": "webRouter"}))

    await factory.ensure_router_added(FastAPI(), make_request("/"))
    assert factory.create_instance("webRouter") is router
    await factory.aclose()

    router.aclose.assert_awaited_once_with()


def test_create_instance_injects_and_caches_configured_dependencies(monkeypatch):
    class BaseService:
        pass

    class CachingService:
        def __init__(self, server, settings):
            self.server = server
            self.settings = settings

    module = SimpleNamespace(
        BaseService=BaseService,
        CachingService=CachingService,
    )
    importer = Mock(return_value=module)
    monkeypatch.setattr(factory_module.importlib, "import_module", importer)
    settings = Settings.model_construct(
        routes={},
        database_id="test-database",
        instances={
            "ThermoServiceInterface": InstanceSettings(
                module="test_services",
                variable=None,
                type="CachingService",
                dependencies={
                    "server": "ThermoService",
                    "settings": "Settings",
                },
            ),
            "ThermoService": InstanceSettings(
                module="test_services",
                variable=None,
                type="BaseService",
            ),
        },
    )
    factory = Factory(settings=settings)

    service = factory.create_instance("ThermoServiceInterface")

    assert isinstance(service, CachingService)
    assert isinstance(service.server, BaseService)
    assert service.settings is settings
    assert factory.create_instance("ThermoServiceInterface") is service
    importer.assert_has_calls(
        [call("test_services"), call("test_services")]
    )


def test_factory_shares_one_dependency_instance_across_repositories(monkeypatch):
    class SharedAsyncClient:
        creations = 0

        def __init__(self, database):
            type(self).creations += 1
            self.database = database

    class Repository:
        def __init__(self, client):
            self.client = client

    module = SimpleNamespace(
        SharedAsyncClient=SharedAsyncClient,
        Repository=Repository,
    )
    monkeypatch.setattr(
        factory_module.importlib,
        "import_module",
        Mock(return_value=module),
    )
    settings = Settings.model_construct(
        routes={},
        database_id="test-database",
        instances={
            "FirestoreAsyncClient": InstanceSettings(
                module="test_services",
                type="SharedAsyncClient",
                dependencies={"database": "Settings.database_id"},
            ),
            "SavedScheduleRepository": InstanceSettings(
                module="test_services",
                type="Repository",
                dependencies={"client": "FirestoreAsyncClient"},
            ),
            "AnotherRepository": InstanceSettings(
                module="test_services",
                type="Repository",
                dependencies={"client": "FirestoreAsyncClient"},
            ),
        },
    )
    factory = Factory(settings=settings)

    saved_schedule_repository = factory.create_instance("SavedScheduleRepository")
    another_repository = factory.create_instance("AnotherRepository")

    assert saved_schedule_repository.client is another_repository.client
    assert saved_schedule_repository.client.database == "test-database"
    assert SharedAsyncClient.creations == 1


def test_create_instance_is_thread_safe(monkeypatch):
    class ConcurrentService:
        creations = 0
        creations_lock = Lock()

        def __init__(self):
            with self.creations_lock:
                type(self).creations += 1
            sleep(0.01)

    monkeypatch.setattr(
        factory_module.importlib,
        "import_module",
        Mock(return_value=SimpleNamespace(ConcurrentService=ConcurrentService)),
    )
    settings = Settings.model_construct(
        routes={},
        instances={
            "ThermoServiceInterface": InstanceSettings(
                module="test_services",
                variable=None,
                type="ConcurrentService",
            ),
        },
    )
    factory = Factory(settings=settings)
    barrier = Barrier(8)

    def create_instance():
        barrier.wait()
        return factory.create_instance("ThermoServiceInterface")

    with ThreadPoolExecutor(max_workers=8) as executor:
        instances = list(executor.map(lambda _: create_instance(), range(8)))

    assert len({id(instance) for instance in instances}) == 1
    assert ConcurrentService.creations == 1
