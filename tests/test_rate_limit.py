import pytest

from app.rate_limit import (
    FORGOT_PASSWORD_EMAIL_LIMIT,
    FORGOT_PASSWORD_IP_LIMIT,
    LOGIN_FAILED_EMAIL_LIMIT,
    LOGIN_IP_LIMIT,
    RESET_PASSWORD_IP_LIMIT,
    RateLimiter,
)


def _login(client, email="ahmed@gmail.com", password="wrong-password"):
    return client.post(
        "/users/login",
        data={"username": email, "password": password},
    )


# ----- the limiter on its own -----

class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_allows_up_to_the_limit_then_blocks():
    limiter = RateLimiter(clock=_Clock())

    for _ in range(3):
        assert limiter.check_and_hit("k", 3, 60) is None

    assert limiter.check_and_hit("k", 3, 60) is not None


def test_limiter_allows_again_after_the_window():
    clock = _Clock()
    limiter = RateLimiter(clock=clock)

    for _ in range(3):
        limiter.check_and_hit("k", 3, 60)

    assert limiter.check_and_hit("k", 3, 60) is not None

    clock.now += 61

    assert limiter.check_and_hit("k", 3, 60) is None


def test_limiter_keys_do_not_affect_each_other():
    limiter = RateLimiter(clock=_Clock())

    for _ in range(3):
        limiter.check_and_hit("a", 3, 60)

    assert limiter.check_and_hit("a", 3, 60) is not None
    assert limiter.check_and_hit("b", 3, 60) is None


def test_limiter_forgets_idle_keys():
    clock = _Clock()
    limiter = RateLimiter(clock=clock)

    for number in range(200):
        limiter.check_and_hit(f"key-{number}", 3, 60)

    clock.now += 120

    # Enough new activity to trigger the cleanup.
    for number in range(600):
        limiter.check_and_hit("busy", 10_000, 60)

    assert set(limiter._hits) == {"busy"}


# ----- login -----

def test_login_is_blocked_after_too_many_wrong_passwords(client, make_user):
    make_user()
    limit, _ = LOGIN_FAILED_EMAIL_LIMIT

    for _ in range(limit):
        assert _login(client).status_code == 401

    response = _login(client)

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0


def test_blocked_login_refuses_even_the_right_password(client, make_user):
    make_user()

    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0]):
        _login(client)

    response = _login(client, password="ahmedtest")

    assert response.status_code == 429


def test_login_block_is_only_for_that_email(client, make_user):
    make_user()
    make_user(email="other@gmail.com")

    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0]):
        _login(client)

    assert _login(client).status_code == 429
    assert (
        _login(client, email="other@gmail.com", password="ahmedtest")
        .status_code
        == 200
    )


def test_successful_login_clears_the_failed_attempts(client, make_user):
    make_user()
    limit, _ = LOGIN_FAILED_EMAIL_LIMIT

    for _ in range(limit - 1):
        _login(client)

    assert _login(client, password="ahmedtest").status_code == 200

    # The counter started again, so it takes a full set of failures to block.
    for _ in range(limit):
        assert _login(client).status_code == 401

    assert _login(client).status_code == 429


def test_unknown_emails_are_limited_the_same_way(client):
    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0]):
        assert _login(client, email="nobody@gmail.com").status_code == 401

    assert _login(client, email="nobody@gmail.com").status_code == 429


def test_login_is_limited_per_ip(client, make_user):
    make_user()
    limit, _ = LOGIN_IP_LIMIT

    for number in range(limit):
        response = _login(
            client, email=f"user{number}@gmail.com", password="x"
        )

        assert response.status_code == 401

    assert _login(client, email="another@gmail.com").status_code == 429


# ----- forgot password -----

def _forgot(client, email):
    return client.post("/users/forgot_password", params={"email": email})


def test_forgot_password_is_limited_per_email(client, make_user):
    make_user()
    limit, _ = FORGOT_PASSWORD_EMAIL_LIMIT

    for _ in range(limit):
        assert _forgot(client, "ahmed@gmail.com").status_code == 200

    response = _forgot(client, "ahmed@gmail.com")

    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_forgot_password_limit_is_the_same_for_unknown_emails(client):
    limit, _ = FORGOT_PASSWORD_EMAIL_LIMIT

    for _ in range(limit):
        assert _forgot(client, "nobody@gmail.com").status_code == 200

    assert _forgot(client, "nobody@gmail.com").status_code == 429


def test_forgot_password_is_limited_per_ip(client):
    limit, _ = FORGOT_PASSWORD_IP_LIMIT

    for number in range(limit):
        assert _forgot(client, f"user{number}@gmail.com").status_code == 200

    assert _forgot(client, "another@gmail.com").status_code == 429


# ----- reset password -----

def test_reset_password_is_limited_per_ip(client):
    limit, _ = RESET_PASSWORD_IP_LIMIT

    for _ in range(limit):
        response = client.post(
            "/users/reset_password",
            json={"token": "not-a-real-token", "new_password": "azouztest"},
        )

        assert response.status_code == 401

    response = client.post(
        "/users/reset_password",
        json={"token": "not-a-real-token", "new_password": "azouztest"},
    )

    assert response.status_code == 429


def test_rate_limiting_can_be_turned_off(client, make_user, monkeypatch):
    make_user()
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")

    for _ in range(LOGIN_FAILED_EMAIL_LIMIT[0] + 3):
        assert _login(client).status_code == 401
