from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.database import get_session
from app.logger import logger
from app.models import User
from app.security_password import verify_password
from app.tokens import create_access_token, create_refresh_token


def login(data: OAuth2PasswordRequestForm = Depends()):
    try:
        with get_session() as session:
            user = session.scalar(
                select(User).where(User.email == data.username)
            )

        if user is None:
            logger.warning(
                "Login failed: email not found"
            )
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password",
            )

        if not verify_password(data.password, user.password):
            logger.warning(
                "Login failed: invalid password for email %s",
                data.username,
            )
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password",
            )

        if not user.is_active:
            logger.warning(
                "Login failed: inactive user %s",
                user.id,
            )
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        if not user.is_verified:
            logger.warning(
                "Login failed: email not verified for user %s",
                user.id,
            )
            raise HTTPException(
                status_code=403,
                detail="Please verify your email",
            )

        access_token = create_access_token(
            data={"sub": str(user.id)}
        )

        refresh_token = create_refresh_token(user.id)[0]

        logger.info(
            "User logged in successfully: %s",
            user.id,
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Unexpected error during login"
        )

        raise HTTPException(
            status_code=500,
            detail="Login failed",
        )
