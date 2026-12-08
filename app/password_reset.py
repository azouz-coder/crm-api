from datetime import datetime, timezone, timedelta
import hashlib
import secrets

from fastapi import HTTPException
from sqlalchemy import select, update

from app.database import get_session
from app.logger import logger
from app.models import PasswordReset, RefreshToken, User
from app.security_password import pwd_context


PASSWORD_RESET_EXPIRE_MINUTES = 10


def forgot_password(email: str):
    """Return a reset token, or None if no email should be sent."""
    try:
        with get_session() as session:
            user = session.scalar(
                select(User).where(User.email == email)
            )

            if user is None:
                logger.warning("Password reset requested for unknown email")
                return None

            user_id = user.id

            if not user.is_active:
                logger.warning(
                    "Password reset requested for inactive user: %s",
                    user_id,
                )
                return None

            token = secrets.token_urlsafe(36)
            token_hash = hashlib.sha256(token.encode()).hexdigest()

            expires_at = (
                datetime.now(timezone.utc)
                + timedelta(minutes=PASSWORD_RESET_EXPIRE_MINUTES)
            ).isoformat()

            session.add(
                PasswordReset(
                    user_id=user_id,
                    token_hash=token_hash,
                    expires_at=expires_at,
                )
            )
            session.commit()

        logger.info("Password reset token created for user: %s", user_id)

        return token

    except Exception:
        logger.exception("Error while creating password reset token")
        raise HTTPException(
            status_code=500,
            detail="Could not create password reset token",
        )


def password_reset(reset):
    token_hash = hashlib.sha256(reset.token.encode()).hexdigest()

    try:
        with get_session() as session:
            row = session.scalar(
                select(PasswordReset).where(
                    PasswordReset.token_hash == token_hash
                )
            )

            if row is None:
                logger.warning("Password reset token not found")
                raise HTTPException(
                    status_code=401,
                    detail="Invalid password reset token",
                )

            reset_id = row.id
            user_id = row.user_id

            if row.used:
                logger.warning(
                    "Password reset token already used: %s",
                    reset_id,
                )
                raise HTTPException(
                    status_code=401,
                    detail="Password reset token has already been used",
                )

            try:
                expires_at = datetime.fromisoformat(row.expires_at)
            except ValueError:
                logger.exception(
                    "Invalid expiration date for password reset: %s",
                    reset_id,
                )
                raise HTTPException(
                    status_code=500,
                    detail="Invalid password reset token data",
                )

            if datetime.now(timezone.utc) > expires_at:
                logger.warning("Password reset token expired: %s", reset_id)
                raise HTTPException(
                    status_code=401,
                    detail="Password reset token has expired",
                )

            # Make sure the user still exists and is active
            user = session.get(User, user_id)

            if user is None:
                logger.warning(
                    "User not found during password reset: %s",
                    user_id,
                )
                raise HTTPException(
                    status_code=404,
                    detail="User not found",
                )

            if not user.is_active:
                raise HTTPException(
                    status_code=403,
                    detail="User account is inactive",
                )

            user.password = pwd_context.hash(reset.new_password)

            # Mark the reset token as used (only once)
            result = session.execute(
                update(PasswordReset)
                .where(
                    PasswordReset.id == reset_id,
                    PasswordReset.used == 0,
                )
                .values(used=1)
            )

            if result.rowcount == 0:
                logger.warning(
                    "Password reset token could not be marked as used: %s",
                    reset_id,
                )
                raise HTTPException(
                    status_code=401,
                    detail="Password reset token is no longer valid",
                )

            # Cancel any other reset links for this user
            session.execute(
                update(PasswordReset)
                .where(PasswordReset.user_id == user_id)
                .values(used=1)
            )

            # Revoke all existing refresh tokens
            session.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == user_id)
                .values(revoked=0)
            )

            session.commit()

        logger.info("Password reset successfully for user: %s", user_id)

        return {
            "message": "Password reset successfully",
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Unexpected error while resetting password")
        raise HTTPException(
            status_code=500,
            detail="Could not reset password",
        )
