import hashlib
import os
from datetime import datetime, timedelta, timezone

import pytest
from db_helpers import get_connection
from fastapi.testclient import TestClient

import app.database as database
import app.users_router as users
from app.email_verification import verification_email
from app.main import app


TEST_DB = "test_crm.db"

token_verification = []


def fake_send_email_verification(email, token):
    token_verification.append(token)


@pytest.fixture
def client(monkeypatch):
    token_verification.clear()

    database.DATABASE = TEST_DB

    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    database.init_db()

    monkeypatch.setattr(
        users,
        "send_verification_email",
        fake_send_email_verification,
    )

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

        cursor.execute(
            """
            INSERT INTO users
            (name, email, password, role, is_active, is_verified)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "ahmed",
                "ahmed@gmail.com",
                "test-password-hash",
                "support",
                1,
                0,
            ),
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        if conn is not None:
            conn.close()


def test_verification_with_correct_token(client):
    user_id = create_test_user()

    token = verification_email(user_id)

    response = client.get(
        f"/users/verify/{token}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == (
        "Email verified successfully"
    )

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT is_verified, is_active
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        assert row[0] == 1
        assert row[1] == 1

    finally:
        if conn is not None:
            conn.close()


def test_verification_with_incorrect_token(client):
    user_id = create_test_user()

    verification_email(user_id)

    response = client.get(
        "/users/verify/invalid-token"
    )

    assert response.status_code == 401

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT is_verified
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        assert row[0] == 0

    finally:
        if conn is not None:
            conn.close()


def test_verification_with_expired_token(client):
    user_id = create_test_user()

    token = verification_email(user_id)

    token_hash = hashlib.sha256(
        token.encode()
    ).hexdigest()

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
            UPDATE email_verifications
            SET expires_at=?
            WHERE token_hash=?
            """,
            (
                expired_at,
                token_hash,
            ),
        )

        assert cursor.rowcount == 1

        conn.commit()

    finally:
        if conn is not None:
            conn.close()

    response = client.get(
        f"/users/verify/{token}"
    )

    assert response.status_code == 401

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT is_verified
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        assert row[0] == 0

    finally:
        if conn is not None:
            conn.close()


def test_verification_token_cannot_be_used_twice(client):
    user_id = create_test_user()

    token = verification_email(user_id)

    first_response = client.get(
        f"/users/verify/{token}"
    )

    assert first_response.status_code == 200

    second_response = client.get(
        f"/users/verify/{token}"
    )

    assert second_response.status_code == 401

def test_verification_activates_new_account(client):
    user_id = create_test_user()

    conn = get_connection()
    conn.execute("UPDATE users SET is_active=0 WHERE id=?", (user_id,))
    conn.commit()
    conn.close()

    token = verification_email(user_id)

    assert client.get(f"/users/verify/{token}").status_code == 200

    conn = get_connection()
    row = conn.execute(
        "SELECT is_active FROM users WHERE id=?",
        (user_id,),
    ).fetchone()
    conn.close()

    assert row[0] == 1
