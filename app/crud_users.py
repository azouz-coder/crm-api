import sqlite3

from fastapi import HTTPException

from app.database import get_connection
from app.logger import logger
from app.security_password import hash_password
from app.tokens import verify_access_token


VALID_ROLES = {
    "admin",
    "sales",
    "support",
}


def create_user(user):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE email=?",
            (user.email,),
        )

        if cursor.fetchone() is not None:
            logger.warning(
                "User email already exists: %s",
                user.email,
            )
            raise HTTPException(
                status_code=409,
                detail="User email already exists",
            )

        password_hash = hash_password(user.password)

        cursor.execute(
            """
            INSERT INTO users
            (name, email, password, role, is_active)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user.name,
                user.email,
                password_hash,
                "support",
                0,
            ),
        )

        conn.commit()

        user_id = cursor.lastrowid

        logger.info(
            "User created successfully: %s",
            user_id,
        )

        return user_id

    except HTTPException:
        raise

    except sqlite3.IntegrityError:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Database error while creating user"
        )

        raise HTTPException(
            status_code=409,
            detail="Could not create user",
        )

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error while creating user"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not create user",
        )

    finally:
        if conn is not None:
            conn.close()


def get_me_user(token: str):
    row = verify_access_token(token)

    if row is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials",
        )

    return {
        "name": row[1],
        "email": row[2],
        "created_at": row[6],
    }


def crud_get_users():
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, email, created_at
            FROM users
            ORDER BY id DESC
            """
        )

        rows = cursor.fetchall()

        return [
            {
                "name": row[1],
                "email": row[2],
                "created_at": row[3],
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


def crud_get_user_id(user_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, email, created_at
            FROM users
            WHERE id=?
            """,
            (user_id,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning(
                "User id not found: %s",
                user_id,
            )

            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        return {
            "name": row[1],
            "email": row[2],
            "created_at": row[3],
        }

    finally:
        if conn is not None:
            conn.close()


def crud_update_user_with_id(user_id: int, user):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE id=?",
            (user_id,),
        )

        if cursor.fetchone() is None:
            logger.warning(
                "User id not found: %s",
                user_id,
            )

            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        values = []
        params = []

        if user.email is not None:
            cursor.execute(
                """
                SELECT id
                FROM users
                WHERE email=? AND id!=?
                """,
                (user.email, user_id),
            )

            if cursor.fetchone() is not None:
                logger.warning(
                    "User email already exists: %s",
                    user.email,
                )

                raise HTTPException(
                    status_code=409,
                    detail="User email already exists",
                )

            values.append("email=?")
            params.append(user.email)

        if user.name is not None:
            values.append("name=?")
            params.append(user.name)

        if not values:
            logger.warning(
                "No user fields provided for update"
            )

            raise HTTPException(
                status_code=400,
                detail="No fields to update",
            )

        params.append(user_id)

        query = f"""
            UPDATE users
            SET {", ".join(values)}
            WHERE id=?
        """

        cursor.execute(query, params)

        conn.commit()

        logger.info(
            "User updated successfully: %s",
            user_id,
        )

        return {
            "message": "User updated successfully",
        }

    except HTTPException:
        raise

    except sqlite3.IntegrityError:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Database error while updating user"
        )

        raise HTTPException(
            status_code=409,
            detail="Could not update user",
        )

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error while updating user"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not update user",
        )

    finally:
        if conn is not None:
            conn.close()


def crud_delete_user_with_id(user_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "DELETE FROM users WHERE id=?",
            (user_id,),
        )

        if cursor.rowcount == 0:
            logger.warning(
                "User id not found: %s",
                user_id,
            )

            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        conn.commit()

        logger.info(
            "User deleted successfully: %s",
            user_id,
        )

        return {
            "message": "User deleted successfully",
        }

    except HTTPException:
        raise

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error while deleting user"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not delete user",
        )

    finally:
        if conn is not None:
            conn.close()


def crud_update_role(user_id: int, role: str):
    conn = None

    try:
        if role not in VALID_ROLES:
            raise HTTPException(
                status_code=400,
                detail="Invalid role",
            )

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE users
            SET role=?
            WHERE id=?
            """,
            (role, user_id),
        )

        if cursor.rowcount == 0:
            logger.warning(
                "User id not found: %s",
                user_id,
            )

            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        conn.commit()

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

    except sqlite3.IntegrityError:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Database error while updating user role"
        )

        raise HTTPException(
            status_code=409,
            detail="Could not update user role",
        )

    except Exception:
        if conn is not None:
            conn.rollback()

        logger.exception(
            "Unexpected error while updating user role"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not update user role",
        )

    finally:
        if conn is not None:
            conn.close()