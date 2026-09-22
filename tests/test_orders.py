import os

import pytest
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


def create_test_user(
    email="ahmed@gmail.com",
    role="admin",
):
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
                email,
                hash_password("ahmedtest"),
                role,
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
        conn = database.get_connection()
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


def create_test_order(customer_id):
    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO orders
            (
                customer_id,
                title,
                description,
                amount,
                status
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                "Water",
                "a liquid",
                3,
                "pending",
            ),
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        if conn is not None:
            conn.close()


def get_headers(role="admin"):
    user_id = create_test_user(
        email=f"{role}@gmail.com",
        role=role,
    )

    token = create_access_token(
        data={
            "sub": str(user_id),
        }
    )

    return {
        "Authorization": f"Bearer {token}",
    }


def test_create_order(client):
    headers = get_headers("admin")

    customer_id = create_test_customer()

    order = {
        "title": "Water",
        "description": "a liquid",
        "amount": 3,
    }

    response = client.post(
        f"/orders/{customer_id}",
        json=order,
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Order created successfully"
    assert "id" in data

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT title, description, amount, status
            FROM orders
            WHERE id=?
            """,
            (data["id"],),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == "Water"
        assert row[1] == "a liquid"
        assert row[2] == 3
        assert row[3] == "pending"

    finally:
        if conn is not None:
            conn.close()


def test_create_order_with_customer_id_not_found(client):
    headers = get_headers("admin")

    order = {
        "title": "Water",
        "description": "a liquid",
        "amount": 3,
    }

    response = client.post(
        "/orders/999999",
        json=order,
        headers=headers,
    )

    assert response.status_code == 404


def test_get_order(client):
    headers = get_headers("admin")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.get(
        f"/orders/{order_id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == order_id
    assert data["customer_id"] == customer_id
    assert data["title"] == "Water"
    assert data["description"] == "a liquid"
    assert data["amount"] == 3
    assert data["status"] == "pending"


def test_get_order_not_found(client):
    headers = get_headers("admin")

    response = client.get(
        "/orders/999999",
        headers=headers,
    )

    assert response.status_code == 404


def test_update_order(client):
    headers = get_headers("sales")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.put(
        f"/orders/{order_id}",
        json={
            "title": "coffee",
            "amount": 4,
        },
        headers=headers,
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT title, description, amount, status
            FROM orders
            WHERE id=?
            """,
            (order_id,),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == "coffee"
        assert row[1] == "a liquid"
        assert row[2] == 4
        assert row[3] == "pending"

    finally:
        if conn is not None:
            conn.close()


def test_update_order_not_found(client):
    headers = get_headers("sales")

    response = client.put(
        "/orders/999999",
        json={
            "title": "coffee",
        },
        headers=headers,
    )

    assert response.status_code == 404


def test_support_cannot_update_order(client):
    headers = get_headers("support")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.put(
        f"/orders/{order_id}",
        json={
            "title": "coffee",
        },
        headers=headers,
    )

    assert response.status_code == 403


def test_update_order_status_by_support(client):
    headers = get_headers("support")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.patch(
        f"/orders/{order_id}/status",
        params={
            "status": "processing",
        },
        headers=headers,
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT status
            FROM orders
            WHERE id=?
            """,
            (order_id,),
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == "processing"

    finally:
        if conn is not None:
            conn.close()


def test_update_order_status_with_invalid_status(client):
    headers = get_headers("support")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.patch(
        f"/orders/{order_id}/status",
        params={
            "status": "invalid",
        },
        headers=headers,
    )

    assert response.status_code == 400


def test_delete_order(client):
    headers = get_headers("admin")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.delete(
        f"/orders/{order_id}",
        headers=headers,
    )

    assert response.status_code == 200

    conn = None

    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id
            FROM orders
            WHERE id=?
            """,
            (order_id,),
        )

        row = cursor.fetchone()

        assert row is None

    finally:
        if conn is not None:
            conn.close()


def test_delete_order_not_found(client):
    headers = get_headers("admin")

    response = client.delete(
        "/orders/999999",
        headers=headers,
    )

    assert response.status_code == 404


def test_sales_cannot_delete_order(client):
    headers = get_headers("sales")

    customer_id = create_test_customer()
    order_id = create_test_order(customer_id)

    response = client.delete(
        f"/orders/{order_id}",
        headers=headers,
    )

    assert response.status_code == 403