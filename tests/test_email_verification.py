import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.email_verification import verification_email
from app.models import EmailVerification, User


def _verification_row(db, token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    db.expire_all()

    return db.scalar(
        select(EmailVerification).where(
            EmailVerification.token_hash == token_hash
        )
    )


def test_verification_with_correct_token(client, make_user, db, reload):
    user_id = make_user(is_verified=0)

    token = verification_email(user_id, db)

    response = client.get(f"/users/verify/{token}")

    assert response.status_code == 200
    assert response.json()["message"] == "Email verified successfully"

    user = reload(User, user_id)

    assert user.is_verified == 1
    assert user.is_active == 1


def test_verification_with_incorrect_token(client, make_user, db, reload):
    user_id = make_user(is_verified=0)

    verification_email(user_id, db)

    response = client.get("/users/verify/invalid-token")

    assert response.status_code == 401
    assert reload(User, user_id).is_verified == 0


def test_verification_with_expired_token(client, make_user, db, reload):
    user_id = make_user(is_verified=0)

    token = verification_email(user_id, db)

    row = _verification_row(db, token)

    assert row is not None

    row.expires_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()
    db.commit()

    response = client.get(f"/users/verify/{token}")

    assert response.status_code == 401
    assert reload(User, user_id).is_verified == 0


def test_verification_token_cannot_be_used_twice(client, make_user, db):
    user_id = make_user(is_verified=0)

    token = verification_email(user_id, db)

    first_response = client.get(f"/users/verify/{token}")

    assert first_response.status_code == 200

    second_response = client.get(f"/users/verify/{token}")

    assert second_response.status_code == 401


def test_verification_activates_new_account(client, make_user, db, reload):
    user_id = make_user(is_verified=0, is_active=0)

    token = verification_email(user_id, db)

    assert client.get(f"/users/verify/{token}").status_code == 200
    assert reload(User, user_id).is_active == 1


def test_verification_token_is_stored_hashed(make_user, db):
    user_id = make_user(is_verified=0)

    token = verification_email(user_id, db)

    row = _verification_row(db, token)

    assert row is not None
    assert row.user_id == user_id
    assert row.token_hash != token
    assert row.used == 0
