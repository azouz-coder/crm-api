from app.models import User
from app.tokens import create_access_token


def test_correct_login(client, make_user):
    make_user(email="ahmed@gmail.com", role="support")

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


def test_login_with_wrong_password(client, make_user):
    make_user(email="ahmed@gmail.com")

    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "999999",
        },
    )

    assert response.status_code == 401


def test_login_with_email_not_verified(client, make_user):
    make_user(email="ahmed@gmail.com", is_verified=0)

    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert response.status_code == 403


def test_login_with_inactive_user(client, make_user):
    make_user(email="ahmed@gmail.com", is_active=0)

    response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert response.status_code == 403


def test_invalid_access_token(client):
    response = client.get(
        "/users/",
        headers={"Authorization": "Bearer yyyyyyyyyyyyyyyyyy"},
    )

    assert response.status_code == 401


def test_get_me(client, make_user):
    user_id = make_user(email="ahmed@gmail.com")

    token = create_access_token(data={"sub": str(user_id)})

    response = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "ahmed@gmail.com"


def test_token_of_deleted_user_is_rejected(client, make_user, db):
    user_id = make_user(email="ahmed@gmail.com")

    token = create_access_token(data={"sub": str(user_id)})

    db.delete(db.get(User, user_id))
    db.commit()

    response = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_authorization_admin_delete_user(
    client, make_user, auth_headers, reload
):
    headers = auth_headers("admin")

    target_id = make_user(email="support@gmail.com", role="support")

    response = client.delete(f"/users/{target_id}", headers=headers)

    assert response.status_code == 200
    assert reload(User, target_id) is None


def test_authorization_sales_delete_user(
    client, make_user, auth_headers, reload
):
    headers = auth_headers("sales")

    target_id = make_user(email="support@gmail.com", role="support")

    response = client.delete(f"/users/{target_id}", headers=headers)

    assert response.status_code == 403
    assert reload(User, target_id) is not None


def test_authorization_support_delete_user(
    client, make_user, auth_headers, reload
):
    headers = auth_headers("support")

    target_id = make_user(email="sales@gmail.com", role="sales")

    response = client.delete(f"/users/{target_id}", headers=headers)

    assert response.status_code == 403
    assert reload(User, target_id) is not None


def test_admin_creates_user_and_verification_email_is_sent(
    client, auth_headers, sent_emails, reload
):
    headers = auth_headers("admin")

    response = client.post(
        "/users/",
        json={
            "name": "newuser",
            "email": "new@gmail.com",
            "password": "newpassword",
        },
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["message"] == "User created successfully."

    assert len(sent_emails) == 1
    assert sent_emails[0]["kind"] == "verification"
    assert sent_emails[0]["email"] == "new@gmail.com"

    # The new account stays inactive until the email is verified.
    verify = client.get(f"/users/verify/{sent_emails[0]['token']}")

    assert verify.status_code == 200

    login = client.post(
        "/users/login",
        data={"username": "new@gmail.com", "password": "newpassword"},
    )

    assert login.status_code == 200


def test_create_user_with_existing_email(client, auth_headers, make_user):
    headers = auth_headers("admin")

    make_user(email="taken@gmail.com")

    response = client.post(
        "/users/",
        json={
            "name": "newuser",
            "email": "taken@gmail.com",
            "password": "newpassword",
        },
        headers=headers,
    )

    assert response.status_code == 409


def test_support_cannot_create_user(client, auth_headers):
    headers = auth_headers("support")

    response = client.post(
        "/users/",
        json={
            "name": "newuser",
            "email": "new@gmail.com",
            "password": "newpassword",
        },
        headers=headers,
    )

    assert response.status_code == 403
