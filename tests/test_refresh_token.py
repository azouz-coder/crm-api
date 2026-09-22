import os

import pytest
from fastapi.testclient import TestClient

import app.database as database
from app.main import app
from app.security_password import hash_password
from app.tokens import create_refresh_token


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
        conn = database.get_connection()
        cursor = conn.cursor()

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
                hash_password("ahmedtest"),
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


def test_valid_refresh_token(client):
    user_id = create_test_user()

    login_response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert login_response.status_code == 200

    data = login_response.json()

    old_access_token = data["access_token"]
    old_refresh_token = data["refresh_token"]

    refresh_response = client.post(
        "/users/refresh",
        params={
            "refresh_token": old_refresh_token,
        },
    )

    assert refresh_response.status_code == 200

    new_data = refresh_response.json()

    assert new_data["access_token"] != old_access_token
    assert new_data["refresh_token"] != old_refresh_token
    assert new_data["token_type"] == "Bearer"

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT revoked
            FROM refresh_tokens
            WHERE hash_refresh=?
            """,
            (
                __import__("hashlib")
                .sha256(
                    old_refresh_token.encode()
                )
                .hexdigest(),
            ),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == 0

    finally:
        if conn is not None:
            conn.close()


def test_revoked_refresh_token(client):
    create_test_user()

    login_response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert login_response.status_code == 200

    old_refresh_token = login_response.json()[
        "refresh_token"
    ]

    refresh_response = client.post(
        "/users/refresh",
        params={
            "refresh_token": old_refresh_token,
        },
    )

    assert refresh_response.status_code == 200

    second_refresh_response = client.post(
        "/users/refresh",
        params={
            "refresh_token": old_refresh_token,
        },
    )

    assert second_refresh_response.status_code == 401


def test_invalid_refresh_token(client):
    response = client.post(
        "/users/refresh",
        params={
            "refresh_token": "999999999",
        },
    )

    assert response.status_code == 401


def test_expired_refresh_token(client):
    user_id = create_test_user()

    token, token_hash, _, _ = create_refresh_token(
        user_id
    )

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE refresh_tokens
            SET expires_at=?
            WHERE hash_refresh=?
            """,
            (
                "2000-01-01T00:00:00+00:00",
                token_hash,
            ),
        )

        assert cursor.rowcount == 1

        conn.commit()

    finally:
        if conn is not None:
            conn.close()

    response = client.post(
        "/users/refresh",
        params={
            "refresh_token": token,
        },
    )

    assert response.status_code == 401


def test_refresh_token_for_inactive_user(client):
    user_id = create_test_user()

    token = create_refresh_token(user_id)[0]

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE users
            SET is_active=0
            WHERE id=?
            """,
            (user_id,),
        )

        assert cursor.rowcount == 1

        conn.commit()

    finally:
        if conn is not None:
            conn.close()

    response = client.post(
        "/users/refresh",
        params={
            "refresh_token": token,
        },
    )

    assert response.status_code == 403