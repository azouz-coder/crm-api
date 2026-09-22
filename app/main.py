import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.customers_router import router as customers_router
from app.orders_router import router as orders_router
from app.users_router import router as users_router


UPLOADS_DIR = "uploads"


def create_app() -> FastAPI:
    app = FastAPI(
        title="CRM API",
        version="1.0.0",
    )

    init_db()

    os.makedirs(UPLOADS_DIR, exist_ok=True)

    app.mount(
        "/uploads",
        StaticFiles(directory=UPLOADS_DIR),
        name="uploads",
    )

    app.include_router(users_router)
    app.include_router(customers_router)
    app.include_router(orders_router)

    return app


app = create_app()