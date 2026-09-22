import os
import sqlite3

from fastapi import HTTPException
from fastapi.responses import FileResponse

from app.database import get_connection
from app.logger import logger


def create_customer(customer):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM customers WHERE email=?",
            (customer.email,)
        )

        if cursor.fetchone():
            logger.warning("Customer email already exists")
            raise HTTPException(
                status_code=409,
                detail="Customer already exists"
            )

        cursor.execute(
            """
            INSERT INTO customers
            (name, email, phone, company, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                customer.name,
                customer.email,
                customer.phone,
                customer.company,
                "active"
            )
        )

        conn.commit()

        logger.info("Customer created successfully")

    except HTTPException:
        raise

    finally:
        if conn is not None:
            conn.close()


def get_customers():
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, email, phone, company, status, created_at
            FROM customers
            """
        )

        rows = cursor.fetchall()

        return [
            {
                "id": row[0],
                "name": row[1],
                "email": row[2],
                "phone": row[3],
                "company": row[4],
                "status": row[5],
                "created_at": row[6]
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


def get_customer_by_id(customer_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, email, phone, company, status, created_at
            FROM customers
            WHERE id=?
            """,
            (customer_id,)
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning("Customer id not found")
            raise HTTPException(
                status_code=404,
                detail="Customer not found"
            )

        return {
            "id": row[0],
            "name": row[1],
            "email": row[2],
            "phone": row[3],
            "company": row[4],
            "status": row[5],
            "created_at": row[6]
        }

    finally:
        if conn is not None:
            conn.close()


def update_customer(customer_id: int, customer):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM customers WHERE id=?",
            (customer_id,)
        )

        if cursor.fetchone() is None:
            logger.warning("Customer id not found")
            raise HTTPException(
                status_code=404,
                detail="Customer not found"
            )

        values = []
        params = []

        if customer.name is not None:
            values.append("name=?")
            params.append(customer.name)

        if customer.email is not None:
            cursor.execute(
                "SELECT id FROM customers WHERE email=? AND id!=?",
                (customer.email, customer_id)
            )

            if cursor.fetchone():
                logger.warning("Customer email already exists")
                raise HTTPException(
                    status_code=409,
                    detail="Customer email already exists"
                )

            values.append("email=?")
            params.append(customer.email)

        if customer.phone is not None:
            values.append("phone=?")
            params.append(customer.phone)

        if customer.company is not None:
            values.append("company=?")
            params.append(customer.company)

        if customer.status is not None:
            values.append("status=?")
            params.append(customer.status)

        if not values:
            logger.warning("No customer fields provided for update")
            raise HTTPException(
                status_code=400,
                detail="No fields to update"
            )

        params.append(customer_id)

        cursor.execute(
            f"UPDATE customers SET {','.join(values)} WHERE id=?",
            params
        )

        conn.commit()

        logger.info("Customer updated successfully")

        return {
            "message": "Customer updated successfully"
        }

    except HTTPException:
        raise

    except sqlite3.IntegrityError:
        if conn is not None:
            conn.rollback()

        logger.warning("Customer update violated a database constraint")

        raise HTTPException(
            status_code=409,
            detail="Customer update conflicts with existing data"
        )

    finally:
        if conn is not None:
            conn.close()


def delete_customer(customer_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "DELETE FROM customers WHERE id=?",
            (customer_id,)
        )

        if cursor.rowcount == 0:
            logger.warning("Customer id not found")
            raise HTTPException(
                status_code=404,
                detail="Customer not found"
            )

        conn.commit()

        logger.info("Customer deleted successfully")

        return {
            "message": "Customer deleted successfully"
        }

    except HTTPException:
        raise

    finally:
        if conn is not None:
            conn.close()


def crud_search_costomer(
    name: str = None,
    email: str = None,
    status: str = None,
    limit: int = 5,
    offset: int = 0
):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        conditions = []
        params = []

        if name:
            conditions.append("name LIKE ?")
            params.append(f"%{name}%")

        if email:
            conditions.append("email = ?")
            params.append(email)

        if status:
            conditions.append("status = ?")
            params.append(status)

        where = ""

        if conditions:
            where = " WHERE " + " AND ".join(conditions)

        params.extend([limit, offset])

        cursor.execute(
            f"""
            SELECT id, name, email, phone, company, status, created_at
            FROM customers
            {where}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            params
        )

        rows = cursor.fetchall()

        return [
            {
                "id": row[0],
                "name": row[1],
                "email": row[2],
                "phone": row[3],
                "company": row[4],
                "status": row[5],
                "created_at": row[6]
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


def crud_get_file(customer_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT file FROM customers WHERE id=?",
            (customer_id,)
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning("Customer id not found")
            raise HTTPException(
                status_code=404,
                detail="Customer not found"
            )

        if row[0] is None:
            logger.warning("Customer file not found")
            raise HTTPException(
                status_code=404,
                detail="File not found"
            )

        path = row[0]

        if not os.path.isfile(path):
            logger.error("Customer file is missing from storage")
            raise HTTPException(
                status_code=404,
                detail="File not found"
            )

        return FileResponse(path)

    except HTTPException:
        raise

    finally:
        if conn is not None:
            conn.close()