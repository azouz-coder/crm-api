from app.models import Order


ORDER = {
    "title": "Water",
    "description": "a liquid",
    "amount": 3,
}


def test_create_order(client, auth_headers, make_customer, reload):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = client.post(
        f"/orders/{customer_id}",
        json=ORDER,
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Order created successfully"
    assert "id" in data

    order = reload(Order, data["id"])

    assert order is not None
    assert order.customer_id == customer_id
    assert order.title == "Water"
    assert order.description == "a liquid"
    assert order.amount == 3
    assert order.status == "pending"


def test_create_order_with_customer_id_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = client.post(
        "/orders/999999",
        json=ORDER,
        headers=headers,
    )

    assert response.status_code == 404


def test_create_order_with_negative_amount(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = client.post(
        f"/orders/{customer_id}",
        json={**ORDER, "amount": -1},
        headers=headers,
    )

    assert response.status_code == 422


def test_support_cannot_create_order(client, auth_headers, make_customer):
    headers = auth_headers("support")
    customer_id = make_customer()

    response = client.post(
        f"/orders/{customer_id}",
        json=ORDER,
        headers=headers,
    )

    assert response.status_code == 403


def test_get_order(client, auth_headers, make_customer, make_order):
    headers = auth_headers("admin")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.get(f"/orders/{order_id}", headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == order_id
    assert data["customer_id"] == customer_id
    assert data["title"] == "Water"
    assert data["description"] == "a liquid"
    assert data["amount"] == 3
    assert data["status"] == "pending"


def test_get_order_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = client.get("/orders/999999", headers=headers)

    assert response.status_code == 404


def test_list_orders(client, auth_headers, make_customer, make_order):
    headers = auth_headers("support")
    customer_id = make_customer()

    make_order(customer_id, title="Water")
    make_order(customer_id, title="Coffee")

    response = client.get("/orders/", headers=headers)

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_search_orders(client, auth_headers, make_customer, make_order):
    headers = auth_headers("support")
    customer_id = make_customer()

    make_order(customer_id, title="Water", status="pending")
    make_order(customer_id, title="Coffee", status="completed")
    make_order(customer_id, title="Coffee beans", status="pending")

    by_title = client.get(
        "/orders/search",
        params={"title": "Coffee"},
        headers=headers,
    )

    assert by_title.status_code == 200
    assert len(by_title.json()) == 2

    by_status = client.get(
        "/orders/search",
        params={"status": "pending"},
        headers=headers,
    )

    assert by_status.status_code == 200
    assert len(by_status.json()) == 2

    limited = client.get(
        "/orders/search",
        params={"limit": 1},
        headers=headers,
    )

    assert len(limited.json()) == 1

    invalid = client.get(
        "/orders/search",
        params={"status": "invalid"},
        headers=headers,
    )

    assert invalid.status_code == 400


def test_update_order(
    client, auth_headers, make_customer, make_order, reload
):
    headers = auth_headers("sales")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.put(
        f"/orders/{order_id}",
        json={"title": "coffee", "amount": 4},
        headers=headers,
    )

    assert response.status_code == 200

    order = reload(Order, order_id)

    assert order.title == "coffee"
    assert order.description == "a liquid"
    assert order.amount == 4
    assert order.status == "pending"


def test_update_order_not_found(client, auth_headers):
    headers = auth_headers("sales")

    response = client.put(
        "/orders/999999",
        json={"title": "coffee"},
        headers=headers,
    )

    assert response.status_code == 404


def test_update_order_without_fields(
    client, auth_headers, make_customer, make_order
):
    headers = auth_headers("sales")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.put(
        f"/orders/{order_id}",
        json={},
        headers=headers,
    )

    assert response.status_code == 400


def test_support_cannot_update_order(
    client, auth_headers, make_customer, make_order
):
    headers = auth_headers("support")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.put(
        f"/orders/{order_id}",
        json={"title": "coffee"},
        headers=headers,
    )

    assert response.status_code == 403


def test_update_order_status_by_support(
    client, auth_headers, make_customer, make_order, reload
):
    headers = auth_headers("support")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.patch(
        f"/orders/{order_id}/status",
        params={"status": "processing"},
        headers=headers,
    )

    assert response.status_code == 200
    assert reload(Order, order_id).status == "processing"


def test_update_order_status_with_invalid_status(
    client, auth_headers, make_customer, make_order, reload
):
    headers = auth_headers("support")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.patch(
        f"/orders/{order_id}/status",
        params={"status": "invalid"},
        headers=headers,
    )

    assert response.status_code == 400
    assert reload(Order, order_id).status == "pending"


def test_sales_cannot_update_order_status(
    client, auth_headers, make_customer, make_order
):
    headers = auth_headers("sales")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.patch(
        f"/orders/{order_id}/status",
        params={"status": "processing"},
        headers=headers,
    )

    assert response.status_code == 403


def test_delete_order(
    client, auth_headers, make_customer, make_order, reload
):
    headers = auth_headers("admin")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.delete(f"/orders/{order_id}", headers=headers)

    assert response.status_code == 200
    assert reload(Order, order_id) is None


def test_delete_order_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = client.delete("/orders/999999", headers=headers)

    assert response.status_code == 404


def test_sales_cannot_delete_order(
    client, auth_headers, make_customer, make_order, reload
):
    headers = auth_headers("sales")
    customer_id = make_customer()
    order_id = make_order(customer_id)

    response = client.delete(f"/orders/{order_id}", headers=headers)

    assert response.status_code == 403
    assert reload(Order, order_id) is not None
