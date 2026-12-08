import os
from datetime import datetime, timedelta, timezone

import pytest
from db_helpers import get_connection
from fastapi.testclient import TestClient

import app.database as database
from app.main import app
from app.security_password import hash_password, pwd_context
from app.password_reset import forgot_password


TEST_DB = "test_crm.db"


@pytest.fixture
def client():
    database.DATABASE = TEST_DB

    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    database.init_db()

    yield TestClient(app)

    try:
        if os.path.exists(TEST_DB):
            os.remove(TEST_DB)
    except PermissionError:
        pass


def create_test_user():
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        password_hash = hash_password("ahmedtest")

        cursor.execute(
            """
            INSERT INTO users
            (
                name,
                email,
                password,
                role,
                is_active,
                is_verified
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "ahmed",
                "ahmed@gmail.com",
                password_hash,
                "support",
                1,
                1,
            ),
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        if conn is not None:
            conn.close()


def create_reset_token(user_id):
    return forgot_password("ahmed@gmail.com")


def test_reset_password_with_correct_token(client):
    user_id = create_test_user()

    token = create_reset_token(user_id)

    response = client.post(
        "/users/reset_password",
        json={
            "token": token,
            "new_password": "azouztest",
        },
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT used
            FROM password_resets
            WHERE user_id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == 1

        cursor.execute(
            """
            SELECT password
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        password_hash = cursor.fetchone()[0]

        assert pwd_context.verify(
            "azouztest",
            password_hash,
        ) is True

    finally:
        if conn is not None:
            conn.close()


def test_reset_password_with_incorrect_token(client):
    user_id = create_test_user()

    response = client.post(
        "/users/reset_password",
        json={
            "token": "99999999",
            "new_password": "azouztest",
        },
    )

    assert response.status_code == 401

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT password
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        password_hash = cursor.fetchone()[0]

        assert pwd_context.verify(
            "azouztest",
            password_hash,
        ) is False

    finally:
        if conn is not None:
            conn.close()


def test_reset_password_with_expired_token(client):
    user_id = create_test_user()

    token = create_reset_token(user_id)

    expired_at = (
        datetime.now(timezone.utc)
        - timedelta(hours=1)
    ).isoformat()

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE password_resets
            SET expires_at=?
            WHERE user_id=?
            """,
            (
                expired_at,
                user_id,
            ),
        )

        assert cursor.rowcount == 1

        conn.commit()

    finally:
        if conn is not None:
            conn.close()

    response = client.post(
        "/users/reset_password",
        json={
            "token": token,
            "new_password": "azouztest",
        },
    )

    assert response.status_code == 401

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT password
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        password_hash = cursor.fetchone()[0]

        assert pwd_context.verify(
            "azouztest",
            password_hash,
        ) is False

    finally:
        if conn is not None:
            conn.close()


def test_reset_password_with_old_token(client):
    user_id = create_test_user()

    token = create_reset_token(user_id)

    first_response = client.post(
        "/users/reset_password",
        json={
            "token": token,
            "new_password": "azouztest",
        },
    )

    assert first_response.status_code == 200

    second_response = client.post(
        "/users/reset_password",
        json={
            "token": token,
            "new_password": "failedtest",
        },
    )

    assert second_response.status_code == 401

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT password
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        password_hash = cursor.fetchone()[0]

        assert pwd_context.verify(
            "azouztest",
            password_hash,
        ) is True

        assert pwd_context.verify(
            "failedtest",
            password_hash,
        ) is False

    finally:
        if conn is not None:
            conn.close()


def test_reset_password_revokes_refresh_tokens(client):
    user_id = create_test_user()

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(days=7)
        ).isoformat()

        cursor.execute(
            """
            INSERT INTO refresh_tokens
            (
                user_id,
                hash_refresh,
                token_type,
                expires_at,
                create_at,
                revoked
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                "test-refresh-hash",
                "refresh",
                expires_at,
                datetime.now(timezone.utc).isoformat(),
                1,
            ),
        )

        conn.commit()

    finally:
        if conn is not None:
            conn.close()

    token = create_reset_token(user_id)

    response = client.post(
        "/users/reset_password",
        json={
            "token": token,
            "new_password": "azouztest",
        },
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT revoked
            FROM refresh_tokens
            WHERE user_id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == 0

    finally:
        if conn is not None:
            conn.close()


def test_reset_password_page(client):
    response = client.get("/users/reset_password")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_forgot_password_unknown_email(client):
    response = client.post(
        "/users/forgot_password",
        params={"email": "nobody@gmail.com"},
    )

    assert response.status_code == 200
