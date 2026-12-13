import os

import requests
from dotenv import load_dotenv

from app.logger import logger

load_dotenv()


RESEND_API_KEY = os.getenv("RESEND_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")


def _send_email(to_email: str, subject: str, body: str) -> bool:
    """Send an email with Resend. Returns True only when it was sent."""
    if not RESEND_API_KEY or not EMAIL_FROM:
        logger.error("Email configuration is missing")
        return False

    try:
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
    except requests.RequestException:
        logger.exception("Could not reach the email service")
        return False

    if not response.ok:
        logger.error(
            "Resend API error: HTTP %s",
            response.status_code,
        )
        return False

    return True


def send_verification_email(email: str, token: str) -> bool:
    verify_url = f"{BASE_URL}/users/verify/{token}"

    return _send_email(
        email,
        "Verify your email",
        f"Please verify your email by clicking this link:\n{verify_url}",
    )


def send_password_reset_email(email: str, token: str) -> bool:
    reset_url = f"{BASE_URL}/users/reset_password#token={token}"

    return _send_email(
        email,
        "Reset Password",
        f"Please reset your password by clicking this link:\n{reset_url}",
    )
