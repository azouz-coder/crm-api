from fastapi import FastAPI

from app.customers_router import router as customers_router
from app.orders_router import router as orders_router
from app.storage import ensure_storage_dirs
from app.users_router import router as users_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="CRM API",
        version="1.0.0",
    )

    # The tables are created by Alembic: alembic upgrade head

    ensure_storage_dirs()

    app.include_router(users_router)
    app.include_router(customers_router)
    app.include_router(orders_router)

    return app


app = create_app()
