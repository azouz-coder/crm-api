import io
import os

import pytest
from db_helpers import get_connection
from fastapi.testclient import TestClient

import app.database as database
from app.main import app
from app.security_password import hash_password
from app.tokens import create_access_token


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


def create_test_admin():
    conn = None

    try:
        conn = get_connection()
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
                "admin",
                "admin@gmail.com",
                hash_password("adminpassword"),
                "admin",
                1,
                1,
            ),
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        if conn is not None:
            conn.close()


def create_test_customer():
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO customers
            (name, email, phone, company, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "adel",
                "adel@gmail.com",
                "0785743578",
                "google",
                "active",
            ),
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        if conn is not None:
            conn.close()


def get_admin_headers():
    admin_id = create_test_admin()

    token = create_access_token(
        data={
            "sub": str(admin_id),
        }
    )

    return {
        "Authorization": f"Bearer {token}",
    }


def test_correct_file(client):
    headers = get_admin_headers()

    customer_id = create_test_customer()

    fake_jpeg = (
        b"\xff\xd8\xff"
        + b"\x00" * 20
    )

    response = client.post(
        f"/customers/{customer_id}/file",
        files={
            "file": (
                "test.jpg",
                io.BytesIO(fake_jpeg),
                "image/jpeg",
            )
        },
        headers=headers,
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT file
            FROM customers
            WHERE id=?
            """,
            (customer_id,),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] is not None
        assert os.path.isfile(row[0])

    finally:
        if conn is not None:
            conn.close()

    file_path = row[0]

    if os.path.isfile(file_path):
        os.remove(file_path)


def test_file_customer_not_found(client):
    headers = get_admin_headers()

    fake_jpeg = (
        b"\xff\xd8\xff"
        + b"\x00" * 20
    )

    response = client.post(
        "/customers/999999999/file",
        files={
            "file": (
                "test.jpg",
                io.BytesIO(fake_jpeg),
                "image/jpeg",
            )
        },
        headers=headers,
    )

    assert response.status_code == 404


def test_file_invalid_content_type(client):
    headers = get_admin_headers()

    customer_id = create_test_customer()

    fake_file = b"not an image"

    response = client.post(
        f"/customers/{customer_id}/file",
        files={
            "file": (
                "test.ico",
                io.BytesIO(fake_file),
                "image/ico",
            )
        },
        headers=headers,
    )

    assert response.status_code == 415


def test_file_invalid_jpeg_signature(client):
    headers = get_admin_headers()

    customer_id = create_test_customer()

    fake_file = (
        b"this is not a real jpeg"
    )

    response = client.post(
        f"/customers/{customer_id}/file",
        files={
            "file": (
                "test.jpg",
                io.BytesIO(fake_file),
                "image/jpeg",
            )
        },
        headers=headers,
    )

    assert response.status_code == 415