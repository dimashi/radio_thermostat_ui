#!/usr/bin/env python3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from server.factory import Factory
from server.web_routes import BASE_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        await app.state.factory.aclose()


def create_app() -> FastAPI:
    app = FastAPI(title="Radio Thermostat API", lifespan=lifespan)

    app.mount("/css", StaticFiles(directory=BASE_DIR / "client" / "css"), name="css")
    app.mount("/js", StaticFiles(directory=BASE_DIR / "client" / "js"), name="js")
    app.mount("/assets", StaticFiles(directory=BASE_DIR / "client" / "assets"), name="assets")

    factory = Factory()
    app.state.factory = factory
    app.state.settings = factory.settings

    @app.middleware("http")
    async def load_routers_on_demand(request: Request, call_next):
        await factory.ensure_router_added(app, request)
        return await call_next(request)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
