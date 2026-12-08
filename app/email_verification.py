from datetime import datetime, timezone, timedelta
import hashlib
import secrets

from fastapi import HTTPException
from sqlalchemy import select, update

from app.database import get_session
from app.logger import logger
from app.models import EmailVerification, User


VERIFICATION_TOKEN_EXPIRE_MINUTES = 10


def verification_email(user_id: int):
    try:
        with get_session() as session:
            # Make sure the user exists
            user = session.get(User, user_id)

            if user is None:
                logger.warning(
                    "Cannot create verification token: user not found"
                )
                raise HTTPException(
                    status_code=404,
                    detail="User not found",
                )

            if user.is_verified:
                raise HTTPException(
                    status_code=400,
                    detail="Email is already verified",
                )

            token = secrets.token_urlsafe(36)
            token_hash = hashlib.sha256(token.encode()).hexdigest()

            expires_at = (
                datetime.now(timezone.utc)
                + timedelta(minutes=VERIFICATION_TOKEN_EXPIRE_MINUTES)
            ).isoformat()

            session.add(
                EmailVerification(
                    user_id=user_id,
                    token_hash=token_hash,
                    expires_at=expires_at,
                )
            )
            session.commit()

        logger.info(
            "Email verification token created for user: %s",
            user_id,
        )

        return token

    except HTTPException:
        raise

    except Exception:
        logger.exception("Error while creating email verification token")
        raise HTTPException(
            status_code=500,
            detail="Could not create verification token",
        )


def get_verification(token: str):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    try:
        with get_session() as session:
            row = session.scalar(
                select(EmailVerification).where(
                    EmailVerification.token_hash == token_hash
                )
            )

            if row is None:
                logger.warning("Email verification token not found")
                raise HTTPException(
                    status_code=401,
                    detail="Invalid verification token",
                )

            verification_id = row.id
            user_id = row.user_id

            if row.used:
                logger.warning(
                    "Email verification token already used: %s",
                    verification_id,
                )
                raise HTTPException(
                    status_code=401,
                    detail="Verification token has already been used",
                )

            try:
                expires_at = datetime.fromisoformat(row.expires_at)
            except ValueError:
                logger.exception(
                    "Invalid expiration date in verification token: %s",
                    verification_id,
                )
                raise HTTPException(
                    status_code=500,
                    detail="Invalid verification token data",
                )

            if datetime.now(timezone.utc) > expires_at:
                logger.warning(
                    "Email verification token expired: %s",
                    verification_id,
                )
                raise HTTPException(
                    status_code=401,
                    detail="Verification token has expired",
                )

            # Make sure the user still exists
            user = session.get(User, user_id)

            if user is None:
                logger.warning(
                    "User not found during email verification: %s",
                    user_id,
                )
                raise HTTPException(
                    status_code=404,
                    detail="User not found",
                )

            # Mark the verification token as used (only once)
            result = session.execute(
                update(EmailVerification)
                .where(
                    EmailVerification.id == verification_id,
                    EmailVerification.used == 0,
                )
                .values(used=1)
            )

            if result.rowcount == 0:
                logger.warning(
                    "Verification token was already used: %s",
                    verification_id,
                )
                raise HTTPException(
                    status_code=401,
                    detail="Verification token has already been used",
                )

            # Verify the email and activate the new account
            user.is_verified = 1
            user.is_active = 1
            session.commit()

        logger.info("Email verified successfully for user: %s", user_id)

        return {
            "message": "Email verified successfully",
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Unexpected error while verifying email")
        raise HTTPException(
            status_code=500,
            detail="Could not verify email",
        )
