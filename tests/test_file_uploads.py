import asyncio
import io
import os

import pytest
from fastapi import HTTPException

from app.customers_router import MAX_FILE_SIZE, READ_CHUNK_SIZE, read_limited
from app.models import Customer
from app.storage import resolve_storage_path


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
    assert os.path.isfile(resolve_storage_path(customer.file))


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
    assert os.path.isfile(resolve_storage_path(new_path))
    assert not os.path.isfile(resolve_storage_path(old_path))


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


def test_file_exactly_at_the_limit_is_accepted(
    client, auth_headers, make_customer
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    content = FAKE_JPEG + b"\x00" * (MAX_FILE_SIZE - len(FAKE_JPEG))

    assert len(content) == MAX_FILE_SIZE

    response = _upload(
        client, customer_id, headers, "max.jpg", content, "image/jpeg"
    )

    assert response.status_code == 200


def test_too_large_file_is_not_saved(
    client, auth_headers, make_customer, reload, tmp_path
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    content = FAKE_JPEG + b"\x00" * (MAX_FILE_SIZE + 1)

    response = _upload(
        client, customer_id, headers, "big.jpg", content, "image/jpeg"
    )

    assert response.status_code == 413
    assert reload(Customer, customer_id).file is None

    uploads = tmp_path / "storage" / "uploads"

    assert not uploads.exists() or list(uploads.iterdir()) == []


class _CountingUpload:
    """A stand-in for UploadFile that counts how many bytes were read."""

    def __init__(self, total_size):
        self.total_size = total_size
        self.served = 0

    async def read(self, size=-1):
        size = min(size, self.total_size - self.served)
        self.served += size

        return b"\x00" * size


def test_read_limited_stops_reading_when_the_limit_is_passed():
    upload = _CountingUpload(total_size=100 * 1024 * 1024)

    with pytest.raises(HTTPException) as error:
        asyncio.run(read_limited(upload))

    assert error.value.status_code == 413
    # It must not read the whole 100 MB before rejecting the file.
    assert upload.served <= MAX_FILE_SIZE + READ_CHUNK_SIZE


def test_file_is_saved_inside_storage_dir_with_a_relative_path(
    client, auth_headers, make_customer, reload, tmp_path
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    _upload(client, customer_id, headers, "a.jpg", FAKE_JPEG, "image/jpeg")

    stored = reload(Customer, customer_id).file

    assert stored.startswith("uploads/")
    assert not os.path.isabs(stored)
    assert os.path.isfile(tmp_path / "storage" / stored)


def test_file_path_outside_storage_dir_is_refused(
    client, auth_headers, make_customer, db
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    customer = db.get(Customer, customer_id)
    customer.file = "../../etc/passwd"
    db.commit()

    response = client.get(f"/customers/file/{customer_id}", headers=headers)

    assert response.status_code == 404


def test_deleting_customer_removes_the_file_from_storage(
    client, auth_headers, make_customer, reload
):
    headers = auth_headers("admin")
    customer_id = make_customer()

    _upload(client, customer_id, headers, "a.jpg", FAKE_JPEG, "image/jpeg")

    full_path = resolve_storage_path(reload(Customer, customer_id).file)

    assert os.path.isfile(full_path)

    response = client.delete(f"/customers/{customer_id}", headers=headers)

    assert response.status_code == 200
    assert not os.path.isfile(full_path)
