import os
import tempfile

# Must be set before the app is imported (tokens.py refuses to start without it).
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")

# Importing the app creates the storage folders, so point them at a temporary
# folder instead of the project directory.
os.environ.setdefault("STORAGE_DIR", tempfile.mkdtemp(prefix="crm-test-storage-"))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

import app.users_router as users_router
from app.database import get_db
from app.main import app
from app.models import Base
from app.rate_limit import limiter
from app.security_password import hash_password
from app.tokens import create_access_token


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """The limiter keeps counters in memory, so start every test clean."""
    limiter.reset()

    yield

    limiter.reset()


@pytest.fixture
def test_db_engine(tmp_path):
    """A fresh, empty database for every test, created with SQLAlchemy.

    By default it is a temporary file, so no database server is needed.
    Set TEST_DATABASE_URL to run the tests on a PostgreSQL test database
    instead (its name must contain "test", because the tables are dropped).
    """
    url = os.getenv("TEST_DATABASE_URL")

    if url:
        name = make_url(url).database or ""

        if "test" not in name:
            pytest.fail(
                "TEST_DATABASE_URL must point to a database whose name "
                "contains 'test' (its tables are dropped after each test)."
            )

        engine = create_engine(url, poolclass=NullPool)
    else:
        engine = create_engine(
            f"sqlite:///{tmp_path / 'test_crm.db'}",
            connect_args={"check_same_thread": False},
            poolclass=NullPool,
        )

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(dbapi_connection, connection_record):
            # SQLite ignores foreign keys (and ON DELETE CASCADE) by default.
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    yield engine

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db(test_db_engine):
    """A session used by the tests to prepare and check data."""
    TestingSession = sessionmaker(bind=test_db_engine)
    session = TestingSession()

    yield session

    session.close()


@pytest.fixture
def sent_emails():
    return []


@pytest.fixture
def client(test_db_engine, monkeypatch, tmp_path, sent_emails):
    TestingSession = sessionmaker(bind=test_db_engine)

    def override_get_db():
        session = TestingSession()

        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    def fake_send_verification_email(email, token):
        sent_emails.append(
            {"kind": "verification", "email": email, "token": token}
        )
        return True

    def fake_send_password_reset_email(email, token):
        sent_emails.append(
            {"kind": "reset", "email": email, "token": token}
        )
        return True

    monkeypatch.setattr(
        users_router,
        "send_verification_email",
        fake_send_verification_email,
    )
    monkeypatch.setattr(
        users_router,
        "send_password_reset_email",
        fake_send_password_reset_email,
    )

    # Every test gets its own empty storage folder for uploaded files.
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))

    yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db):
    from app.models import User

    def _make_user(
        email="ahmed@gmail.com",
        role="support",
        is_active=1,
        is_verified=1,
        password="ahmedtest",
        name="ahmed",
    ):
        user = User(
            name=name,
            email=email,
            password=hash_password(password),
            role=role,
            is_active=is_active,
            is_verified=is_verified,
        )
        db.add(user)
        db.commit()

        return user.id

    return _make_user


@pytest.fixture
def make_customer(db):
    from app.models import Customer

    def _make_customer(
        name="adel",
        email="adel@gmail.com",
        phone="0785743578",
        company="google",
        status="active",
    ):
        customer = Customer(
            name=name,
            email=email,
            phone=phone,
            company=company,
            status=status,
        )
        db.add(customer)
        db.commit()

        return customer.id

    return _make_customer


@pytest.fixture
def make_order(db):
    from app.models import Order

    def _make_order(
        customer_id,
        title="Water",
        description="a liquid",
        amount=3,
        status="pending",
    ):
        order = Order(
            customer_id=customer_id,
            title=title,
            description=description,
            amount=amount,
            status=status,
        )
        db.add(order)
        db.commit()

        return order.id

    return _make_order


@pytest.fixture
def auth_headers(make_user):
    def _auth_headers(role="admin"):
        user_id = make_user(email=f"{role}@gmail.com", role=role)

        token = create_access_token(data={"sub": str(user_id)})

        return {"Authorization": f"Bearer {token}"}

    return _auth_headers


@pytest.fixture
def reload(db):
    """Read a row again from the database (ignores the session cache)."""

    def _reload(model, pk):
        db.expire_all()
        return db.get(model, pk)

    return _reload
