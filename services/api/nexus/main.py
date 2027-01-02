from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import auth, health, hub, mission


def create_app() -> FastAPI:
    app = FastAPI(title="Nexus AI")
    settings = health.Settings()  # type: ignore[call-arg]
    app.include_router(health.routes(settings))
    app.include_router(auth.routes(settings))
    app.include_router(mission.routes(settings))
    app.include_router(hub.incoming(settings))

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Invalid request fields"}, status_code=422)

    return app
