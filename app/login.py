from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from app.database import get_connection
from app.logger import logger
from app.security_password import verify_password
from app.tokens import create_access_token, create_refresh_token


def login(data: OAuth2PasswordRequestForm = Depends()):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, email, password, is_active, is_verified
            FROM users
            WHERE email=?
            """,
            (data.username,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning(
                "Login failed: email not found"
            )
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password",
            )

        if not verify_password(data.password, row[2]):
            logger.warning(
                "Login failed: invalid password for email %s",
                data.username,
            )
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password",
            )

        if not row[3]:
            logger.warning(
                "Login failed: inactive user %s",
                row[0],
            )
            raise HTTPException(
                status_code=403,
                detail="User account is inactive",
            )

        if not row[4]:
            logger.warning(
                "Login failed: email not verified for user %s",
                row[0],
            )
            raise HTTPException(
                status_code=403,
                detail="Please verify your email",
            )

        access_token = create_access_token(
            data={"sub": str(row[0])}
        )

        refresh_token = create_refresh_token(row[0])[0]

        logger.info(
            "User logged in successfully: %s",
            row[0],
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
        }

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error during login"
        )

        raise HTTPException(
            status_code=500,
            detail="Login failed",
        )

    finally:
        if conn is not None:
            conn.close()