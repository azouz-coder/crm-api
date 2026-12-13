from sqlalchemy import select

from app.models import Customer, Order


CUSTOMER = {
    "name": "Sara Ali",
    "email": "sara@gmail.com",
    "phone": "0785743578",
    "company": "Google",
}


def test_create_customer(client, auth_headers, db):
    headers = auth_headers("admin")

    response = client.post("/customers/", json=CUSTOMER, headers=headers)

    assert response.status_code == 200
    assert response.json()["message"] == "Customer created successfully"

    customer = db.scalar(
        select(Customer).where(Customer.email == "sara@gmail.com")
    )

    assert customer is not None
    assert customer.name == "Sara Ali"
    assert customer.company == "Google"
    assert customer.status == "active"


def test_sales_can_create_customer(client, auth_headers):
    headers = auth_headers("sales")

    response = client.post("/customers/", json=CUSTOMER, headers=headers)

    assert response.status_code == 200


def test_support_cannot_create_customer(client, auth_headers):
    headers = auth_headers("support")

    response = client.post("/customers/", json=CUSTOMER, headers=headers)

    assert response.status_code == 403


def test_create_customer_with_existing_email(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")

    make_customer(email="sara@gmail.com")

    response = client.post("/customers/", json=CUSTOMER, headers=headers)

    assert response.status_code == 409


def test_create_customer_with_invalid_data(client, auth_headers):
    headers = auth_headers("admin")

    response = client.post(
        "/customers/",
        json={**CUSTOMER, "email": "not-an-email"},
        headers=headers,
    )

    assert response.status_code == 422


def test_customers_require_login(client):
    assert client.get("/customers/").status_code == 401


def test_list_customers(client, auth_headers, make_customer):
    headers = auth_headers("support")

    make_customer(name="adel", email="adel@gmail.com")
    make_customer(name="omar", email="omar@gmail.com")

    response = client.get("/customers/", headers=headers)

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_customer(client, auth_headers, make_customer):
    headers = auth_headers("support")
    customer_id = make_customer()

    response = client.get(f"/customers/{customer_id}", headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == customer_id
    assert data["name"] == "adel"
    assert data["email"] == "adel@gmail.com"
    assert data["status"] == "active"


def test_get_customer_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = client.get("/customers/999999", headers=headers)

    assert response.status_code == 404


def test_update_customer(client, auth_headers, make_customer, reload):
    headers = auth_headers("sales")
    customer_id = make_customer()

    response = client.patch(
        f"/customers/{customer_id}",
        json={"company": "Microsoft", "status": "inactive"},
        headers=headers,
    )

    assert response.status_code == 200

    customer = reload(Customer, customer_id)

    assert customer.company == "Microsoft"
    assert customer.status == "inactive"
    assert customer.name == "adel"


def test_update_customer_without_fields(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = client.patch(
        f"/customers/{customer_id}",
        json={},
        headers=headers,
    )

    assert response.status_code == 400


def test_update_customer_with_existing_email(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")

    make_customer(name="adel", email="adel@gmail.com")
    other_id = make_customer(name="omar", email="omar@gmail.com")

    response = client.patch(
        f"/customers/{other_id}",
        json={"email": "adel@gmail.com"},
        headers=headers,
    )

    assert response.status_code == 409


def test_update_customer_with_invalid_status(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = client.patch(
        f"/customers/{customer_id}",
        json={"status": "vip"},
        headers=headers,
    )

    assert response.status_code == 422


def test_update_customer_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = client.patch(
        "/customers/999999",
        json={"company": "Microsoft"},
        headers=headers,
    )

    assert response.status_code == 404


def test_support_cannot_update_customer(
    client, auth_headers, make_customer
):
    headers = auth_headers("support")
    customer_id = make_customer()

    response = client.patch(
        f"/customers/{customer_id}",
        json={"company": "Microsoft"},
        headers=headers,
    )

    assert response.status_code == 403


def test_delete_customer(client, auth_headers, make_customer, reload):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = client.delete(f"/customers/{customer_id}", headers=headers)

    assert response.status_code == 200
    assert reload(Customer, customer_id) is None


def test_delete_customer_also_deletes_its_orders(
    client, auth_headers, make_customer, make_order, reload
):
    headers = auth_headers("admin")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.delete(f"/customers/{customer_id}", headers=headers)

    assert response.status_code == 200
    assert reload(Order, order_id) is None


def test_delete_customer_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = client.delete("/customers/999999", headers=headers)

    assert response.status_code == 404


def test_sales_cannot_delete_customer(
    client, auth_headers, make_customer, reload
):
    headers = auth_headers("sales")
    customer_id = make_customer()

    response = client.delete(f"/customers/{customer_id}", headers=headers)

    assert response.status_code == 403
    assert reload(Customer, customer_id) is not None


def test_search_customers(client, auth_headers, make_customer):
    headers = auth_headers("support")

    make_customer(name="adel ahmed", email="adel@gmail.com", status="active")
    make_customer(name="adel omar", email="adel2@gmail.com", status="lead")
    make_customer(name="sara", email="sara@gmail.com", status="active")

    by_name = client.get(
        "/customers/search",
        params={"name": "adel"},
        headers=headers,
    )

    assert by_name.status_code == 200
    assert len(by_name.json()) == 2

    by_status = client.get(
        "/customers/search",
        params={"status": "active"},
        headers=headers,
    )

    assert len(by_status.json()) == 2

    by_email = client.get(
        "/customers/search",
        params={"email": "sara@gmail.com"},
        headers=headers,
    )

    assert [c["name"] for c in by_email.json()] == ["sara"]


def test_search_customers_pagination(client, auth_headers, make_customer):
    headers = auth_headers("support")

    for number in range(3):
        make_customer(name=f"customer{number}", email=f"c{number}@gmail.com")

    first_page = client.get(
        "/customers/search",
        params={"limit": 2, "offset": 0},
        headers=headers,
    )

    second_page = client.get(
        "/customers/search",
        params={"limit": 2, "offset": 2},
        headers=headers,
    )

    assert len(first_page.json()) == 2
    assert len(second_page.json()) == 1


def test_search_customers_with_invalid_limit(client, auth_headers):
    headers = auth_headers("support")

    response = client.get(
        "/customers/search",
        params={"limit": 0},
        headers=headers,
    )

    assert response.status_code == 422
