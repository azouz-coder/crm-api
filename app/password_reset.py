from datetime import datetime, timezone, timedelta
import hashlib
import secrets

from fastapi import HTTPException

from app.database import get_connection
from app.logger import logger
from app.security_password import pwd_context


PASSWORD_RESET_EXPIRE_MINUTES = 10


def forgot_password(email: str):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, is_active FROM users WHERE email=?",
            (email,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning(
                "Password reset requested for unknown email"
            )
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        if not row[1]:
            logger.warning(
                "Password reset requested for inactive user: %s",
                row[0],
            )
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        token = secrets.token_urlsafe(36)

        token_hash = hashlib.sha256(
            token.encode()
        ).hexdigest()

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(minutes=PASSWORD_RESET_EXPIRE_MINUTES)
        ).isoformat()

        cursor.execute(
            """
            INSERT INTO password_resets
            (user_id, token_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (row[0], token_hash, expires_at),
        )

        conn.commit()

        logger.info(
            "Password reset token created for user: %s",
            row[0],
        )

        return token

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Error while creating password reset token"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not create password reset token",
        )

    finally:
        if conn is not None:
            conn.close()


def password_reset(reset):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        token_hash = hashlib.sha256(
            reset.token.encode()
        ).hexdigest()

        cursor.execute(
            """
            SELECT id, user_id, token_hash, expires_at, used
            FROM password_resets
            WHERE token_hash=?
            """,
            (token_hash,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning(
                "Password reset token not found"
            )
            raise HTTPException(
                status_code=401,
                detail="Invalid password reset token",
            )

        reset_id = row[0]
        user_id = row[1]
        expires_at = row[3]
        used = row[4]

        if used:
            logger.warning(
                "Password reset token already used: %s",
                reset_id,
            )
            raise HTTPException(
                status_code=401,
                detail="Password reset token has already been used",
            )

        try:
            expires_at = datetime.fromisoformat(expires_at)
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
            logger.warning(
                "Password reset token expired: %s",
                reset_id,
            )
            raise HTTPException(
                status_code=401,
                detail="Password reset token has expired",
            )

        # Make sure the user still exists and is active
        cursor.execute(
            """
            SELECT id, is_active
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        user = cursor.fetchone()

        if user is None:
            logger.warning(
                "User not found during password reset: %s",
                user_id,
            )
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        if not user[1]:
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        new_password_hash = pwd_context.hash(
            reset.new_password
        )

        cursor.execute(
            """
            UPDATE users
            SET password=?
            WHERE id=?
            """,
            (new_password_hash, user_id),
        )

        if cursor.rowcount == 0:
            conn.rollback()
            logger.warning(
                "Password update failed for user: %s",
                user_id,
            )
            raise HTTPException(
                status_code=500,
                detail="Could not reset password",
            )

        # Mark the reset token as used
        cursor.execute(
            """
            UPDATE password_resets
            SET used=1
            WHERE id=? AND used=0
            """,
            (reset_id,),
        )

        if cursor.rowcount == 0:
            conn.rollback()
            logger.warning(
                "Password reset token could not be marked as used: %s",
                reset_id,
            )
            raise HTTPException(
                status_code=401,
                detail="Password reset token is no longer valid",
            )

        # Revoke all existing refresh tokens
        cursor.execute(
            """
            UPDATE refresh_tokens
            SET revoked=0
            WHERE user_id=? AND revoked=1
            """,
            (user_id,),
        )

        conn.commit()

        logger.info(
            "Password reset successfully for user: %s",
            user_id,
        )

        return {
            "message": "Password reset successfully",
        }

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error while resetting password"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not reset password",
        )

    finally:
        if conn is not None:
            conn.close()