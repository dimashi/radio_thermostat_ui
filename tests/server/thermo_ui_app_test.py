from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import thermo_ui_app


def test_create_app_uses_factory_in_middleware(monkeypatch):
    factory = Mock()
    factory.ensure_router_added = AsyncMock()
    factory.aclose = AsyncMock()
    factory_constructor = Mock(return_value=factory)
    monkeypatch.setattr(thermo_ui_app, "Factory", factory_constructor)

    app = thermo_ui_app.create_app()

    assert isinstance(app, FastAPI)
    assert app.state.factory is factory
    assert app.state.settings is factory.settings
    with TestClient(app) as client:
        response = client.get("/not-found")

    assert response.status_code == 404
    factory_constructor.assert_called_once_with()
    factory.ensure_router_added.assert_awaited_once()
    middleware_app, request = factory.ensure_router_added.await_args.args
    assert middleware_app is app
    assert request.url.path == "/not-found"


@pytest.mark.asyncio
async def test_lifespan_closes_factory_even_when_application_fails():
    app = FastAPI()
    factory = Mock()
    factory.aclose = AsyncMock()
    app.state.factory = factory

    with pytest.raises(RuntimeError, match="application failed"):
        async with thermo_ui_app.lifespan(app):
            raise RuntimeError("application failed")

    factory.aclose.assert_awaited_once_with()
