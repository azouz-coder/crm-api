from fastapi import HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.logger import logger
from app.models import User
from app.security_password import verify_password
from app.tokens import create_access_token, create_refresh_token


def login(data: OAuth2PasswordRequestForm, db: Session):
    try:
        user = db.scalar(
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

        user_id = user.id

        access_token = create_access_token(
            data={"sub": str(user_id)},
            token_version=user.token_version,
        )

        refresh_token = create_refresh_token(user_id, db)[0]

        logger.info(
            "User logged in successfully: %s",
            user_id,
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
        }

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        logger.exception(
            "Unexpected error during login"
        )

        raise HTTPException(
            status_code=500,
            detail="Login failed",
        )
