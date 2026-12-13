import io
import os

from app.models import Customer


FAKE_JPEG = b"\xff\xd8\xff" + b"\x00" * 20
FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


def _upload(client, customer_id, headers, name, content, content_type):
    return client.post(
        f"/customers/{customer_id}/file",
        files={"file": (name, io.BytesIO(content), content_type)},
        headers=headers,
    )


def test_correct_file(client, auth_headers, make_customer, reload):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = _upload(
        client, customer_id, headers, "test.jpg", FAKE_JPEG, "image/jpeg"
    )

    assert response.status_code == 200

    customer = reload(Customer, customer_id)

    assert customer.file is not None
    assert customer.file.endswith(".jpg")
    assert os.path.isfile(customer.file)


def test_get_uploaded_file(client, auth_headers, make_customer):
    headers = auth_headers("admin")
    customer_id = make_customer()

    _upload(client, customer_id, headers, "a.png", FAKE_PNG, "image/png")

    response = client.get(f"/customers/file/{customer_id}", headers=headers)

    assert response.status_code == 200
    assert response.content == FAKE_PNG


def test_get_file_when_customer_has_no_file(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = client.get(f"/customers/file/{customer_id}", headers=headers)

    assert response.status_code == 404


def test_new_file_replaces_the_old_one(
    client, auth_headers, make_customer, reload
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    _upload(client, customer_id, headers, "a.jpg", FAKE_JPEG, "image/jpeg")

    old_path = reload(Customer, customer_id).file

    _upload(client, customer_id, headers, "b.png", FAKE_PNG, "image/png")

    new_path = reload(Customer, customer_id).file

    assert new_path != old_path
    assert os.path.isfile(new_path)
    assert not os.path.isfile(old_path)


def test_file_customer_not_found(client, auth_headers):
    headers = auth_headers("admin")

    response = _upload(
        client, 999999999, headers, "test.jpg", FAKE_JPEG, "image/jpeg"
    )

    assert response.status_code == 404


def test_file_invalid_content_type(client, auth_headers, make_customer):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = _upload(
        client, customer_id, headers, "test.ico", b"not an image", "image/ico"
    )

    assert response.status_code == 415


def test_file_invalid_jpeg_signature(
    client, auth_headers, make_customer, reload
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    response = _upload(
        client,
        customer_id,
        headers,
        "test.jpg",
        b"this is not a real jpeg",
        "image/jpeg",
    )

    assert response.status_code == 415
    assert reload(Customer, customer_id).file is None


def test_file_too_large(client, auth_headers, make_customer):
    headers = auth_headers("admin")
    customer_id = make_customer()

    content = FAKE_JPEG + b"\x00" * (5 * 1024 * 1024)

    response = _upload(
        client, customer_id, headers, "big.jpg", content, "image/jpeg"
    )

    assert response.status_code == 413


def test_support_cannot_upload_file(client, auth_headers, make_customer):
    headers = auth_headers("support")
    customer_id = make_customer()

    response = _upload(
        client, customer_id, headers, "test.jpg", FAKE_JPEG, "image/jpeg"
    )

    assert response.status_code == 403
