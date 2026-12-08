from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.models import Base


DATABASE = "crm_system.db"

_engines = {}


def _enable_foreign_keys(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


def get_engine():
    # DATABASE is read on every call so the tests can point it elsewhere.
    engine = _engines.get(DATABASE)

    if engine is None:
        engine = create_engine(
            f"sqlite:///{DATABASE}",
            connect_args={"check_same_thread": False},
            poolclass=NullPool,
        )
        event.listen(engine, "connect", _enable_foreign_keys)
        _engines[DATABASE] = engine

    return engine


def get_session() -> Session:
    # Closing a session rolls back anything that was not committed.
    return Session(get_engine())


def init_db():
    Base.metadata.create_all(get_engine())
