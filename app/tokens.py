import hashlib
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

from app.database import get_connection
from app.security_password import auth2_scheme
from app.logger import logger


load_dotenv()


SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7


if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is not configured")


def create_access_token(data: dict) -> str:
    to_encode = data.copy()

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    to_encode.update(
        {
            "jti": str(uuid.uuid4()),
            "exp": expires_at,
            "token_type": "access",
        }
    )

    return jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def verify_access_token(token: str):
    conn = None

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        user_id = payload.get("sub")

        if payload.get("token_type") != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid access token",
            )

        if user_id is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid access token",
            )

        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=401,
                detail="Invalid access token",
            )

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, email, password, role,
                   is_active, created_at, is_verified
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning(
                "Access token belongs to a deleted user: %s",
                user_id,
            )
            raise HTTPException(
                status_code=401,
                detail="Invalid access token",
            )

        if not row[5]:
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        return row

    except HTTPException:
        raise

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid access token",
        )

    finally:
        if conn is not None:
            conn.close()


def create_refresh_token(user_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Make sure the user exists
        cursor.execute(
            "SELECT id FROM users WHERE id=?",
            (user_id,),
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        token = secrets.token_urlsafe(36)

        token_hash = hashlib.sha256(
            token.encode()
        ).hexdigest()

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        ).isoformat()

        created_at = datetime.now(
            timezone.utc
        ).isoformat()

        cursor.execute(
            """
            INSERT INTO refresh_tokens
            (
                user_id,
                hash_refresh,
                token_type,
                expires_at,
                create_at,
                revoked
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                token_hash,
                "refresh",
                expires_at,
                created_at,
                1,
            ),
        )

        conn.commit()

        logger.info(
            "Refresh token created for user: %s",
            user_id,
        )

        return (
            token,
            token_hash,
            expires_at,
            created_at,
        )

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Error while creating refresh token"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not create refresh token",
        )

    finally:
        if conn is not None:
            conn.close()


def verify_refresh_token(token: str):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        token_hash = hashlib.sha256(
            token.encode()
        ).hexdigest()

        cursor.execute(
            """
            SELECT
                id,
                user_id,
                hash_refresh,
                token_type,
                expires_at,
                create_at,
                revoked
            FROM refresh_tokens
            WHERE hash_refresh=?
            """,
            (token_hash,),
        )

        row = cursor.fetchone()

        if row is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token",
            )

        if row[3] != "refresh":
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token",
            )

        if not row[6]:
            raise HTTPException(
                status_code=401,
                detail="Refresh token has been revoked",
            )

        try:
            expires_at = datetime.fromisoformat(
                row[4]
            )
        except ValueError:
            logger.exception(
                "Invalid refresh token expiration date"
            )
            raise HTTPException(
                status_code=500,
                detail="Invalid refresh token data",
            )

        if datetime.now(timezone.utc) > expires_at:
            raise HTTPException(
                status_code=401,
                detail="Refresh token has expired",
            )

        cursor.execute(
            """
            SELECT id, name, email, password, role,
                   is_active, created_at, is_verified
            FROM users
            WHERE id=?
            """,
            (row[1],),
        )

        user = cursor.fetchone()

        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token",
            )

        if not user[5]:
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        return row

    except HTTPException:
        raise

    finally:
        if conn is not None:
            conn.close()


def revoked_token(token: str):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        token_hash = hashlib.sha256(
            token.encode()
        ).hexdigest()

        cursor.execute(
            """
            UPDATE refresh_tokens
            SET revoked=0
            WHERE hash_refresh=? AND revoked=1
            """,
            (token_hash,),
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=401,
                detail="Invalid or revoked refresh token",
            )

        conn.commit()

        logger.info(
            "Refresh token revoked successfully"
        )

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Error while revoking refresh token"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not revoke refresh token",
        )

    finally:
        if conn is not None:
            conn.close()


def require_admin(roles: list[str]):
    def role_token(
        token: str = Depends(auth2_scheme),
    ):
        row = verify_access_token(token)

        if row[4] not in roles:
            raise HTTPException(
                status_code=403,
                detail="You don't have permission",
            )

        return row

    return role_token