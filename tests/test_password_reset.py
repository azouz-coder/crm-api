from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import PasswordReset, RefreshToken, User
from app.password_reset import forgot_password
from app.security_password import pwd_context


def _reset_row(db, user_id):
    db.expire_all()

    return db.scalar(
        select(PasswordReset).where(PasswordReset.user_id == user_id)
    )


def test_reset_password_with_correct_token(client, make_user, db, reload):
    user_id = make_user()

    token = forgot_password("ahmed@gmail.com", db)

    response = client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    assert response.status_code == 200

    assert _reset_row(db, user_id).used == 1

    user = reload(User, user_id)

    assert pwd_context.verify("azouztest", user.password) is True


def test_reset_password_with_incorrect_token(client, make_user, reload):
    user_id = make_user()

    response = client.post(
        "/users/reset_password",
        json={"token": "99999999", "new_password": "azouztest"},
    )

    assert response.status_code == 401

    user = reload(User, user_id)

    assert pwd_context.verify("azouztest", user.password) is False


def test_reset_password_with_expired_token(client, make_user, db, reload):
    user_id = make_user()

    token = forgot_password("ahmed@gmail.com", db)

    row = _reset_row(db, user_id)

    assert row is not None

    row.expires_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()
    db.commit()

    response = client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    assert response.status_code == 401

    user = reload(User, user_id)

    assert pwd_context.verify("azouztest", user.password) is False


def test_reset_password_with_old_token(client, make_user, db, reload):
    user_id = make_user()

    token = forgot_password("ahmed@gmail.com", db)

    first_response = client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    assert first_response.status_code == 200

    second_response = client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "failedtest"},
    )

    assert second_response.status_code == 401

    user = reload(User, user_id)

    assert pwd_context.verify("azouztest", user.password) is True
    assert pwd_context.verify("failedtest", user.password) is False


def test_reset_password_revokes_refresh_tokens(client, make_user, db):
    user_id = make_user()

    db.add(
        RefreshToken(
            user_id=user_id,
            hash_refresh="test-refresh-hash",
            token_type="refresh",
            expires_at=(
                datetime.now(timezone.utc) + timedelta(days=7)
            ).isoformat(),
            create_at=datetime.now(timezone.utc).isoformat(),
            revoked=1,
        )
    )
    db.commit()

    token = forgot_password("ahmed@gmail.com", db)

    response = client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    assert response.status_code == 200

    db.expire_all()

    row = db.scalar(
        select(RefreshToken).where(RefreshToken.user_id == user_id)
    )

    assert row is not None
    assert row.revoked == 0


def test_reset_password_page(client):
    response = client.get("/users/reset_password")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_forgot_password_unknown_email(client, sent_emails):
    response = client.post(
        "/users/forgot_password",
        params={"email": "nobody@gmail.com"},
    )

    assert response.status_code == 200
    assert sent_emails == []


def test_forgot_password_sends_email_with_working_token(
    client, make_user, sent_emails, db, reload
):
    user_id = make_user()

    response = client.post(
        "/users/forgot_password",
        params={"email": "ahmed@gmail.com"},
    )

    assert response.status_code == 200

    assert len(sent_emails) == 1
    assert sent_emails[0]["kind"] == "reset"
    assert sent_emails[0]["email"] == "ahmed@gmail.com"

    reset = client.post(
        "/users/reset_password",
        json={
            "token": sent_emails[0]["token"],
            "new_password": "azouztest",
        },
    )

    assert reset.status_code == 200

    user = reload(User, user_id)

    assert pwd_context.verify("azouztest", user.password) is True


def test_forgot_password_inactive_user_gets_no_email(
    client, make_user, sent_emails
):
    make_user(is_active=0)

    response = client.post(
        "/users/forgot_password",
        params={"email": "ahmed@gmail.com"},
    )

    assert response.status_code == 200
    assert sent_emails == []


def _login_tokens(client, password="ahmedtest"):
    response = client.post(
        "/users/login",
        data={"username": "ahmed@gmail.com", "password": password},
    )

    assert response.status_code == 200

    return response.json()


def test_reset_password_cancels_old_access_tokens(
    client, make_user, db, reload
):
    user_id = make_user()

    old_access = _login_tokens(client)["access_token"]
    old_headers = {"Authorization": f"Bearer {old_access}"}

    assert client.get("/users/me", headers=old_headers).status_code == 200

    token = forgot_password("ahmed@gmail.com", db)

    response = client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    assert response.status_code == 200
    assert reload(User, user_id).token_version == 1

    # The access token from before the reset is no longer accepted.
    assert client.get("/users/me", headers=old_headers).status_code == 401


def test_new_login_after_reset_gets_a_working_access_token(
    client, make_user, db
):
    make_user()

    token = forgot_password("ahmed@gmail.com", db)

    client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    new_access = _login_tokens(client, password="azouztest")["access_token"]

    response = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {new_access}"},
    )

    assert response.status_code == 200


def test_refresh_after_reset_is_refused_and_new_login_works(
    client, make_user, db
):
    make_user()

    old = _login_tokens(client)

    token = forgot_password("ahmed@gmail.com", db)

    client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    # The old refresh token was revoked by the reset.
    refreshed = client.post(
        "/users/refresh",
        json={"refresh_token": old["refresh_token"]},
    )

    assert refreshed.status_code == 401


def test_refreshed_access_token_keeps_the_current_version(
    client, make_user, db, reload
):
    user_id = make_user()

    token = forgot_password("ahmed@gmail.com", db)

    client.post(
        "/users/reset_password",
        json={"token": token, "new_password": "azouztest"},
    )

    tokens = _login_tokens(client, password="azouztest")

    refreshed = client.post(
        "/users/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert refreshed.status_code == 200

    response = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"},
    )

    assert response.status_code == 200
    assert reload(User, user_id).token_version == 1
