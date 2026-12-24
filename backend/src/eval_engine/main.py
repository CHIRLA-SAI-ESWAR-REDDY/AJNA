import asyncio
from fastapi.responses import JSONResponse
from pymongo.errors import ConnectionFailure
from fastapi import FastAPI, HTTPException
from .database import get_database
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from .api.routes import exam_monitor, auth, sessions, websocket, reports, admin, accounts, assignments, interviews
from .events.event_bus import EventBus
from .config import settings
from .database import connect_to_mongo, close_mongo_connection, create_indexes


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.event_bus = EventBus()
    app.state.connection_manager = websocket.manager

    try:
        await connect_to_mongo()
        await create_indexes()
        clock = asyncio.create_task(assignments.exam_clock())
        try:
            yield
        finally:
            clock.cancel()
            await asyncio.gather(clock, return_exceptions=True)
    finally:
        await close_mongo_connection()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(websocket.router)
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(accounts.router)
app.include_router(assignments.router)
app.include_router(interviews.router)
app.include_router(exam_monitor.router)

@app.exception_handler(ConnectionFailure)
async def database_unavailable(request, exc):
    return JSONResponse(status_code=503, headers={"Retry-After": "5"},
                        content={"detail": "Database unavailable. Check saved progress before retrying."})


@app.get("/health")
async def health_check():
    try:
        await get_database().command("ping")
    except Exception as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ok", "app": settings.app_name, "database": "ok"}
