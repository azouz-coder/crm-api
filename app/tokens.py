import hashlib
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from jose import JWTError, jwt
from sqlalchemy import select, update

from app.database import get_session
from app.models import RefreshToken, User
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


def verify_access_token(token: str) -> User:
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid access token",
        )

    user_id = payload.get("sub")

    if payload.get("token_type") != "access" or user_id is None:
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

    with get_session() as session:
        user = session.get(User, user_id)

    if user is None:
        logger.warning(
            "Access token belongs to a deleted user: %s",
            user_id,
        )
        raise HTTPException(
            status_code=401,
            detail="Invalid access token",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="User account is inactive",
        )

    return user


def create_refresh_token(user_id: int):
    try:
        with get_session() as session:
            # Make sure the user exists
            if session.get(User, user_id) is None:
                raise HTTPException(
                    status_code=404,
                    detail="User not found",
                )

            token = secrets.token_urlsafe(36)
            token_hash = hashlib.sha256(token.encode()).hexdigest()

            now = datetime.now(timezone.utc)
            expires_at = (
                now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
            ).isoformat()
            created_at = now.isoformat()

            session.add(
                RefreshToken(
                    user_id=user_id,
                    hash_refresh=token_hash,
                    token_type="refresh",
                    expires_at=expires_at,
                    create_at=created_at,
                    revoked=1,
                )
            )
            session.commit()

        logger.info("Refresh token created for user: %s", user_id)

        return (
            token,
            token_hash,
            expires_at,
            created_at,
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception("Error while creating refresh token")
        raise HTTPException(
            status_code=500,
            detail="Could not create refresh token",
        )


def verify_refresh_token(token: str) -> RefreshToken:
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with get_session() as session:
        row = session.scalar(
            select(RefreshToken).where(
                RefreshToken.hash_refresh == token_hash
            )
        )

        if row is None or row.token_type != "refresh":
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token",
            )

        if not row.revoked:
            raise HTTPException(
                status_code=401,
                detail="Refresh token has been revoked",
            )

        try:
            expires_at = datetime.fromisoformat(row.expires_at)
        except ValueError:
            logger.exception("Invalid refresh token expiration date")
            raise HTTPException(
                status_code=500,
                detail="Invalid refresh token data",
            )

        if datetime.now(timezone.utc) > expires_at:
            raise HTTPException(
                status_code=401,
                detail="Refresh token has expired",
            )

        user = session.get(User, row.user_id)

        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        return row


def revoked_token(token: str):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    try:
        with get_session() as session:
            result = session.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.hash_refresh == token_hash,
                    RefreshToken.revoked == 1,
                )
                .values(revoked=0)
            )

            if result.rowcount == 0:
                raise HTTPException(
                    status_code=401,
                    detail="Invalid or revoked refresh token",
                )

            session.commit()

        logger.info("Refresh token revoked successfully")

    except HTTPException:
        raise

    except Exception:
        logger.exception("Error while revoking refresh token")
        raise HTTPException(
            status_code=500,
            detail="Could not revoke refresh token",
        )


def require_admin(roles: list[str]):
    def role_token(
        token: str = Depends(auth2_scheme),
    ):
        user = verify_access_token(token)

        if user.role not in roles:
            raise HTTPException(
                status_code=403,
                detail="You don't have permission",
            )

        return user

    return role_token