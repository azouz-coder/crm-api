import sqlite3

from fastapi import HTTPException

from app.database import get_connection
from app.logger import logger


VALID_ORDER_STATUSES = {
    "pending",
    "processing",
    "completed",
    "cancelled",
}


def create_order(customer_id: int, order):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Make sure the customer exists.
        cursor.execute(
            "SELECT id FROM customers WHERE id=?",
            (customer_id,),
        )
        if cursor.fetchone() is None:
            logger.warning("Customer id not found: %s", customer_id)
            raise HTTPException(
                status_code=404,
                detail="Customer not found",
            )

        cursor.execute(
            """
            INSERT INTO orders
            (customer_id, title, description, amount, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                order.title,
                order.description,
                order.amount,
                "pending",
            ),
        )

        conn.commit()

        order_id = cursor.lastrowid

        logger.info("Order created successfully: %s", order_id)

        return {
            "id": order_id,
            "message": "Order created successfully",
        }

    except HTTPException:
        raise

    except sqlite3.IntegrityError:
        if conn is not None:
            conn.rollback()

        logger.exception("Database error while creating order")
        raise HTTPException(
            status_code=409,
            detail="Could not create order",
        )

    finally:
        if conn is not None:
            conn.close()


def crud_get_orders():
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                id,
                customer_id,
                title,
                description,
                amount,
                status,
                created_at
            FROM orders
            ORDER BY id DESC
            """
        )

        rows = cursor.fetchall()

        return [
            {
                "id": row[0],
                "customer_id": row[1],
                "title": row[2],
                "description": row[3],
                "amount": row[4],
                "status": row[5],
                "created_at": row[6],
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


def crud_get_order(order_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                id,
                customer_id,
                title,
                description,
                amount,
                status,
                created_at
            FROM orders
            WHERE id=?
            """,
            (order_id,),
        )

        row = cursor.fetchone()

        if row is None:
            logger.warning("Order id not found: %s", order_id)
            raise HTTPException(
                status_code=404,
                detail="Order not found",
            )

        return {
            "id": row[0],
            "customer_id": row[1],
            "title": row[2],
            "description": row[3],
            "amount": row[4],
            "status": row[5],
            "created_at": row[6],
        }

    finally:
        if conn is not None:
            conn.close()


def crud_update_order(order_id: int, order):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Make sure the order exists first.
        cursor.execute(
            "SELECT id FROM orders WHERE id=?",
            (order_id,),
        )

        if cursor.fetchone() is None:
            logger.warning("Order id not found: %s", order_id)
            raise HTTPException(
                status_code=404,
                detail="Order not found",
            )

        values = []
        params = []

        if order.title is not None:
            values.append("title=?")
            params.append(order.title)

        if order.description is not None:
            values.append("description=?")
            params.append(order.description)

        if order.amount is not None:
            values.append("amount=?")
            params.append(order.amount)

        if not values:
            logger.warning("No order fields provided for update")
            raise HTTPException(
                status_code=400,
                detail="No fields to update",
            )

        params.append(order_id)

        query = f"""
            UPDATE orders
            SET {", ".join(values)}
            WHERE id=?
        """

        cursor.execute(query, params)
        conn.commit()

        logger.info("Order updated successfully: %s", order_id)

        return {
            "message": "Order updated successfully",
        }

    except HTTPException:
        raise

    except sqlite3.IntegrityError:
        if conn is not None:
            conn.rollback()

        logger.exception("Database error while updating order")
        raise HTTPException(
            status_code=409,
            detail="Could not update order",
        )

    finally:
        if conn is not None:
            conn.close()


def crud_update_order_status(order_id: int, status: str):
    conn = None

    try:
        if status not in VALID_ORDER_STATUSES:
            raise HTTPException(
                status_code=400,
                detail="Invalid order status",
            )

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE orders
            SET status=?
            WHERE id=?
            """,
            (status, order_id),
        )

        if cursor.rowcount == 0:
            logger.warning("Order id not found: %s", order_id)
            raise HTTPException(
                status_code=404,
                detail="Order not found",
            )

        conn.commit()

        logger.info(
            "Order status updated successfully: %s -> %s",
            order_id,
            status,
        )

        return {
            "message": "Order status updated successfully",
        }

    finally:
        if conn is not None:
            conn.close()


def crud_delete_order(order_id: int):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "DELETE FROM orders WHERE id=?",
            (order_id,),
        )

        if cursor.rowcount == 0:
            logger.warning("Order id not found: %s", order_id)
            raise HTTPException(
                status_code=404,
                detail="Order not found",
            )

        conn.commit()

        logger.info("Order deleted successfully: %s", order_id)

        return {
            "message": "Order deleted successfully",
        }

    finally:
        if conn is not None:
            conn.close()


def crud_search_order(
    title: str = None,
    status: str = None,
    limit: int = 5,
    offset: int = 0,
):
    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        conditions = []
        params = []

        if title:
            conditions.append("title LIKE ?")
            params.append(f"%{title}%")

        if status:
            if status not in VALID_ORDER_STATUSES:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid order status",
                )

            conditions.append("status=?")
            params.append(status)

        where_clause = ""

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)

        query = f"""
            SELECT
                id,
                customer_id,
                title,
                description,
                amount,
                status,
                created_at
            FROM orders
            {where_clause}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
        """

        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [
            {
                "id": row[0],
                "customer_id": row[1],
                "title": row[2],
                "description": row[3],
                "amount": row[4],
                "status": row[5],
                "created_at": row[6],
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()