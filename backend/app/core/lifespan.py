from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.database import close_database, connect_database


@asynccontextmanager
async def application_lifespan(_: FastAPI):
    await connect_database()
    yield
    await close_database()
