import secrets
import hashlib
import os
import requests

from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()


def create_hash_token():
    token = secrets.token_urlsafe(32)
    hash_token = hashlib.sha256(token.encode()).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    return token, hash_token, expires_at


RESEND_API_KEY = os.getenv("RESEND_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")


def _send_email(to_email: str, subject: str, body: str):
    if not RESEND_API_KEY or not EMAIL_FROM:
        raise RuntimeError("Email configuration is missing")

    response = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "from": EMAIL_FROM,
            "to": [to_email],
            "subject": subject,
            "text": body,
        },
        timeout=15,
    )

    if not response.ok:
        raise RuntimeError(
            f"Resend API error: HTTP {response.status_code}"
        )

    return response.json()


def send_verification_email(email: str, token: str):
    verify_url = f"{BASE_URL}/users/verify-email?token={token}"

    _send_email(
        email,
        "Verify your email",
        f"Please verify your email by clicking this link:\n{verify_url}"
    )


def send_password_reset_email(email: str, token: str):
    reset_url = f"{BASE_URL}/users/reset-password#token={token}"

    _send_email(
        email,
        "Reset Password",
        f"Please reset your password by clicking this link:\n{reset_url}"
    )