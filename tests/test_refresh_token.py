import hashlib

from app.models import RefreshToken, User
from app.tokens import create_refresh_token


def _token_row(db, token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    db.expire_all()

    return db.query(RefreshToken).filter_by(hash_refresh=token_hash).first()


def test_valid_refresh_token(client, make_user, db):
    make_user()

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
        json={"refresh_token": old_refresh_token},
    )

    assert refresh_response.status_code == 200

    new_data = refresh_response.json()

    assert new_data["access_token"] != old_access_token
    assert new_data["refresh_token"] != old_refresh_token
    assert new_data["token_type"] == "Bearer"

    # revoked = 0 means the old token can no longer be used.
    old_row = _token_row(db, old_refresh_token)

    assert old_row is not None
    assert old_row.revoked == 0

    new_row = _token_row(db, new_data["refresh_token"])

    assert new_row is not None
    assert new_row.revoked == 1


def test_revoked_refresh_token(client, make_user):
    make_user()

    login_response = client.post(
        "/users/login",
        data={
            "username": "ahmed@gmail.com",
            "password": "ahmedtest",
        },
    )

    assert login_response.status_code == 200

    old_refresh_token = login_response.json()["refresh_token"]

    refresh_response = client.post(
        "/users/refresh",
        json={"refresh_token": old_refresh_token},
    )

    assert refresh_response.status_code == 200

    second_refresh_response = client.post(
        "/users/refresh",
        json={"refresh_token": old_refresh_token},
    )

    assert second_refresh_response.status_code == 401


def test_invalid_refresh_token(client):
    response = client.post(
        "/users/refresh",
        json={"refresh_token": "999999999"},
    )

    assert response.status_code == 401


def test_expired_refresh_token(client, make_user, db):
    user_id = make_user()

    token = create_refresh_token(user_id, db)[0]

    row = _token_row(db, token)

    assert row is not None

    row.expires_at = "2000-01-01T00:00:00+00:00"
    db.commit()

    response = client.post(
        "/users/refresh",
        json={"refresh_token": token},
    )

    assert response.status_code == 401


def test_refresh_token_for_inactive_user(client, make_user, db):
    user_id = make_user()

    token = create_refresh_token(user_id, db)[0]

    user = db.get(User, user_id)
    user.is_active = 0
    db.commit()

    response = client.post(
        "/users/refresh",
        json={"refresh_token": token},
    )

    assert response.status_code == 403
