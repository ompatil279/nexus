from fastapi import FastAPI

from .health import Settings, routes


def create_app() -> FastAPI:
    app = FastAPI(title="Nexus AI")
    app.include_router(routes(Settings()))  # type: ignore[call-arg]
    return app
