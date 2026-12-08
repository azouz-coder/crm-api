import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv

from app.logger import logger


load_dotenv()


SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
EMAIL = os.getenv("EMAIL")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")

RESET_PASSWORD_URL = os.getenv(
    "RESET_PASSWORD_URL",
    "http://localhost:8000/users/reset_password",
)

VERIFY_EMAIL_URL = os.getenv(
    "VERIFY_EMAIL_URL",
    "http://localhost:8000/users/verify",
)

SMTP_TIMEOUT = 10


def _send_email(
    recipient: str,
    subject: str,
    content: str,
) -> bool:
    if not SMTP_HOST or not EMAIL or not EMAIL_PASSWORD:
        logger.error(
            "SMTP configuration is incomplete"
        )
        return False

    message = EmailMessage()
    message["From"] = EMAIL
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(content)

    try:
        with smtplib.SMTP(
            SMTP_HOST,
            SMTP_PORT,
            timeout=SMTP_TIMEOUT,
        ) as server:
            server.starttls()
            server.login(
                EMAIL,
                EMAIL_PASSWORD,
            )
            server.send_message(message)

        logger.info(
            "Email sent successfully to %s",
            recipient,
        )

        return True

    except (smtplib.SMTPException, OSError):
        logger.exception(
            "Failed to send email to %s",
            recipient,
        )
        return False


def send_password_reset(
    email: str,
    token: str,
) -> bool:
    reset_url = (
        f"{RESET_PASSWORD_URL}#token={token}"
    )

    content = (
        "Please reset your password by opening "
        "the following link:\n\n"
        f"{reset_url}"
    )

    return _send_email(
        recipient=email,
        subject="Reset your password",
        content=content,
    )


def send_verification_email(
    email: str,
    token: str,
) -> bool:
    verify_url = (
        f"{VERIFY_EMAIL_URL}/{token}"
    )

    content = (
        "Please verify your email by opening "
        "the following link:\n\n"
        f"{verify_url}"
    )

    return _send_email(
        recipient=email,
        subject="Verify your email",
        content=content,
    )