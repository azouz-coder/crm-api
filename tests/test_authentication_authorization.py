import os

import pytest
from db_helpers import get_connection
from fastapi.testclient import TestClient

import app.database as database
import app.users_router as users
from app.main import app
from app.security_password import hash_password
from app.tokens import create_access_token


TEST_DB = "test_crm.db"


@pytest.fixture
def client(monkeypatch):
    database.DATABASE = TEST_DB

    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    database.init_db()

    monkeypatch.setattr(
        users,
        "send_verification_email",
        lambda email, token: True,
    )

    yield TestClient(app)

    try:
        if os.path.exists(TEST_DB):
            os.remove(TEST_DB)
    except PermissionError:
        pass


def create_test_user(
    email="ahmed@gmail.com",
    role="support",
    is_active=1,
    is_verified=1,
):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        password_hash = hash_password("ahmedtest")

        cursor.execute(
            """
            INSERT INTO users
            (name, email, password, role, is_active, is_verified)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "ahmed",
                email,
                password_hash,
                role,
                is_active,
                is_verified,
            ),
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        if conn is not None:
            conn.close()


def create_test_admin():
    return create_test_user(
        email="admin@gmail.com",
        role="admin",
        is_active=1,
        is_verified=1,
    )


def test_correct_login(client):
    create_test_user(
        email="ahmed@gmail.com",
        role="support",
        is_active=1,
        is_verified=1,
    )

    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "Bearer"


def test_login_with_email_not_found(client):
    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert response.status_code == 401


def test_login_with_wrong_password(client):
    create_test_user(
        email="ahmed@gmail.com",
        role="support",
        is_active=1,
        is_verified=1,
    )

    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "999999",
        },
    )

    assert response.status_code == 401


def test_login_with_email_not_verified(client):
    create_test_user(
        email="ahmed@gmail.com",
        role="support",
        is_active=1,
        is_verified=0,
    )

    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert response.status_code == 403


def test_invalid_access_token(client):
    headers = {
        "Authorization": "Bearer yyyyyyyyyyyyyyyyyy",
    }

    response = client.get(
        "/users/",
        headers=headers,
    )

    assert response.status_code == 401


def test_authorization_admin_delete_user(client):
    admin_id = create_test_admin()

    target_id = create_test_user(
        email="support@gmail.com",
        role="support",
        is_active=1,
        is_verified=1,
    )

    token = create_access_token(
        data={
            "sub": str(admin_id),
        }
    )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    response = client.delete(
        f"/users/{target_id}",
        headers=headers,
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE id=?",
            (target_id,),
        )

        assert cursor.fetchone() is None

    finally:
        if conn is not None:
            conn.close()


def test_authorization_sales_delete_user(client):
    sales_id = create_test_user(
        email="sales@gmail.com",
        role="sales",
        is_active=1,
        is_verified=1,
    )

    target_id = create_test_user(
        email="support@gmail.com",
        role="support",
        is_active=1,
        is_verified=1,
    )

    token = create_access_token(
        data={
            "sub": str(sales_id),
        }
    )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    response = client.delete(
        f"/users/{target_id}",
        headers=headers,
    )

    assert response.status_code == 403

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE id=?",
            (target_id,),
        )

        assert cursor.fetchone() is not None

    finally:
        if conn is not None:
            conn.close()


def test_authorization_support_delete_user(client):
    support_id = create_test_user(
        email="support1@gmail.com",
        role="support",
        is_active=1,
        is_verified=1,
    )

    target_id = create_test_user(
        email="sales@gmail.com",
        role="sales",
        is_active=1,
        is_verified=1,
    )

    token = create_access_token(
        data={
            "sub": str(support_id),
        }
    )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    response = client.delete(
        f"/users/{target_id}",
        headers=headers,
    )

    assert response.status_code == 403

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE id=?",
            (target_id,),
        )

        assert cursor.fetchone() is not None

    finally:
        if conn is not None:
            conn.close()