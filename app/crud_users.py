from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)

    if user is None:
        logger.warning("User id not found: %s", user_id)
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return user


def create_user(user, db: Session):
    try:
        existing = db.scalar(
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
        db.add(new_user)
        db.commit()

        logger.info("User created successfully: %s", new_user.id)

        return new_user.id

    except HTTPException:
        raise

    except IntegrityError:
        db.rollback()
        logger.exception("Database error while creating user")
        raise HTTPException(
            status_code=409,
            detail="Could not create user",
        )

    except Exception:
        db.rollback()
        logger.exception("Unexpected error while creating user")
        raise HTTPException(
            status_code=500,
            detail="Could not create user",
        )


def get_me_user(token: str, db: Session):
    return _user_to_dict(verify_access_token(token, db))


def crud_get_users(db: Session):
    users = db.scalars(
        select(User).order_by(User.id.desc())
    ).all()

    return [_user_to_dict(user) for user in users]


def crud_get_user_id(user_id: int, db: Session):
    return _user_to_dict(_get_user_or_404(db, user_id))


def crud_update_user_with_id(user_id: int, user, db: Session):
    try:
        db_user = _get_user_or_404(db, user_id)

        if user.email is not None:
            other = db.scalar(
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

        db.commit()

        logger.info("User updated successfully: %s", user_id)

        return {
            "message": "User updated successfully",
        }

    except HTTPException:
        raise

    except IntegrityError:
        db.rollback()
        logger.exception("Database error while updating user")
        raise HTTPException(
            status_code=409,
            detail="Could not update user",
        )

    except Exception:
        db.rollback()
        logger.exception("Unexpected error while updating user")
        raise HTTPException(
            status_code=500,
            detail="Could not update user",
        )


def crud_delete_user_with_id(user_id: int, db: Session):
    try:
        db.delete(_get_user_or_404(db, user_id))
        db.commit()

        logger.info("User deleted successfully: %s", user_id)

        return {
            "message": "User deleted successfully",
        }

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        logger.exception("Unexpected error while deleting user")
        raise HTTPException(
            status_code=500,
            detail="Could not delete user",
        )


def crud_update_role(user_id: int, role: str, db: Session):
    if role not in VALID_ROLES:
        raise HTTPException(
            status_code=400,
            detail="Invalid role",
        )

    try:
        _get_user_or_404(db, user_id).role = role
        db.commit()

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
        db.rollback()
        logger.exception("Database error while updating user role")
        raise HTTPException(
            status_code=409,
            detail="Could not update user role",
        )

    except Exception:
        db.rollback()
        logger.exception("Unexpected error while updating user role")
        raise HTTPException(
            status_code=500,
            detail="Could not update user role",
        )
