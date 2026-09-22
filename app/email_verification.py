from datetime import datetime, timezone, timedelta
import hashlib
import secrets

from fastapi import HTTPException

from app.database import get_connection
from app.logger import logger


VERIFICATION_TOKEN_EXPIRE_MINUTES = 10


def verification_email(user_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Make sure the user exists
        cursor.execute(
            "SELECT id, is_verified FROM users WHERE id=?",
            (user_id,),
        )
        user = cursor.fetchone()

        if user is None:
            logger.warning("Cannot create verification token: user not found")
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        if user[1]:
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

        cursor.execute(
            """
            INSERT INTO email_verifications
            (user_id, token_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (user_id, token_hash, expires_at),
        )

        conn.commit()

        logger.info(
            "Email verification token created for user: %s",
            user_id,
        )

        return token

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Error while creating email verification token"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not create verification token",
        )

    finally:
        if conn is not None:
            conn.close()


def get_verification(token: str):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        token_hash = hashlib.sha256(token.encode()).hexdigest()

        cursor.execute(
            """
            SELECT id, user_id, token_hash, expires_at, used
            FROM email_verifications
            WHERE token_hash=?
            """,
            (token_hash,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning("Email verification token not found")
            raise HTTPException(
                status_code=401,
                detail="Invalid verification token",
            )

        verification_id = row[0]
        user_id = row[1]
        expires_at = row[3]
        used = row[4]

        if used:
            logger.warning(
                "Email verification token already used: %s",
                verification_id,
            )
            raise HTTPException(
                status_code=401,
                detail="Verification token has already been used",
            )

        try:
            expires_at = datetime.fromisoformat(expires_at)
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
        cursor.execute(
            "SELECT id FROM users WHERE id=?",
            (user_id,),
        )

        if cursor.fetchone() is None:
            logger.warning(
                "User not found during email verification: %s",
                user_id,
            )
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        # Mark the verification token as used
        cursor.execute(
            """
            UPDATE email_verifications
            SET used=1
            WHERE id=? AND used=0
            """,
            (verification_id,),
        )

        if cursor.rowcount == 0:
            conn.rollback()
            logger.warning(
                "Verification token was already used: %s",
                verification_id,
            )
            raise HTTPException(
                status_code=401,
                detail="Verification token has already been used",
            )

        # Verify the user's email
        cursor.execute(
            """
            UPDATE users
            SET is_verified=1
            WHERE id=?
            """,
            (user_id,),
        )

        if cursor.rowcount == 0:
            conn.rollback()
            logger.warning(
                "Failed to verify user email: %s",
                user_id,
            )
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        conn.commit()

        logger.info(
            "Email verified successfully for user: %s",
            user_id,
        )

        return {
            "message": "Email verified successfully",
        }

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error while verifying email"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not verify email",
        )

    finally:
        if conn is not None:
            conn.close()