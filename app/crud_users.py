from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import get_session
from app.logger import logger
from app.models import User
from app.security_password import hash_password
from app.tokens import verify_access_token


VALID_ROLES = {
    "admin",
    "sales",
    "support",
}


def _user_to_dict(user: User) -> dict:
    return {
        "name": user.name,
        "email": user.email,
        "created_at": user.created_at,
    }


def _get_user_or_404(session, user_id: int) -> User:
    user = session.get(User, user_id)

    if user is None:
        logger.warning("User id not found: %s", user_id)
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return user


def create_user(user):
    try:
        with get_session() as session:
            existing = session.scalar(
                select(User.id).where(User.email == user.email)
            )

            if existing is not None:
                logger.warning("User email already exists: %s", user.email)
                raise HTTPException(
                    status_code=409,
                    detail="User email already exists",
                )

            new_user = User(
                name=user.name,
                email=user.email,
                password=hash_password(user.password),
                role="support",
                is_active=0,
            )
            session.add(new_user)
            session.commit()

            logger.info("User created successfully: %s", new_user.id)

            return new_user.id

    except HTTPException:
        raise

    except IntegrityError:
        logger.exception("Database error while creating user")
        raise HTTPException(
            status_code=409,
            detail="Could not create user",
        )

    except Exception:
        logger.exception("Unexpected error while creating user")
        raise HTTPException(
            status_code=500,
            detail="Could not create user",
        )


def get_me_user(token: str):
    return _user_to_dict(verify_access_token(token))


def crud_get_users():
    with get_session() as session:
        users = session.scalars(
            select(User).order_by(User.id.desc())
        ).all()

        return [_user_to_dict(user) for user in users]


def crud_get_user_id(user_id: int):
    with get_session() as session:
        return _user_to_dict(_get_user_or_404(session, user_id))


def crud_update_user_with_id(user_id: int, user):
    try:
        with get_session() as session:
            db_user = _get_user_or_404(session, user_id)

            if user.email is not None:
                other = session.scalar(
                    select(User.id).where(
                        User.email == user.email,
                        User.id != user_id,
                    )
                )

                if other is not None:
                    logger.warning("User email already exists: %s", user.email)
                    raise HTTPException(
                        status_code=409,
                        detail="User email already exists",
                    )

            changes = user.model_dump(exclude_none=True)

            if not changes:
                logger.warning("No user fields provided for update")
                raise HTTPException(
                    status_code=400,
                    detail="No fields to update",
                )

            for field, value in changes.items():
                setattr(db_user, field, value)

            session.commit()

            logger.info("User updated successfully: %s", user_id)

            return {
                "message": "User updated successfully",
            }

    except HTTPException:
        raise

    except IntegrityError:
        logger.exception("Database error while updating user")
        raise HTTPException(
            status_code=409,
            detail="Could not update user",
        )

    except Exception:
        logger.exception("Unexpected error while updating user")
        raise HTTPException(
            status_code=500,
            detail="Could not update user",
        )


def crud_delete_user_with_id(user_id: int):
    try:
        with get_session() as session:
            session.delete(_get_user_or_404(session, user_id))
            session.commit()

            logger.info("User deleted successfully: %s", user_id)

            return {
                "message": "User deleted successfully",
            }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Unexpected error while deleting user")
        raise HTTPException(
            status_code=500,
            detail="Could not delete user",
        )


def crud_update_role(user_id: int, role: str):
    if role not in VALID_ROLES:
        raise HTTPException(
            status_code=400,
            detail="Invalid role",
        )

    try:
        with get_session() as session:
            _get_user_or_404(session, user_id).role = role
            session.commit()

            logger.info(
                "User role updated successfully: %s -> %s",
                user_id,
                role,
            )

            return {
                "message": "User role updated successfully",
            }

    except HTTPException:
        raise

    except IntegrityError:
        logger.exception("Database error while updating user role")
        raise HTTPException(
            status_code=409,
            detail="Could not update user role",
        )

    except Exception:
        logger.exception("Unexpected error while updating user role")
        raise HTTPException(
            status_code=500,
            detail="Could not update user role",
        )
