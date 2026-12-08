from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import get_session
from app.logger import logger
from app.models import Customer, Order


VALID_ORDER_STATUSES = {
    "pending",
    "processing",
    "completed",
    "cancelled",
}


def _order_to_dict(order: Order) -> dict:
    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "title": order.title,
        "description": order.description,
        "amount": order.amount,
        "status": order.status,
        "created_at": order.created_at,
    }


def _get_order_or_404(session, order_id: int) -> Order:
    order = session.get(Order, order_id)

    if order is None:
        logger.warning("Order id not found: %s", order_id)
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    return order


def create_order(customer_id: int, order):
    with get_session() as session:
        # Make sure the customer exists.
        if session.get(Customer, customer_id) is None:
            logger.warning("Customer id not found: %s", customer_id)
            raise HTTPException(
                status_code=404,
                detail="Customer not found",
            )

        new_order = Order(
            customer_id=customer_id,
            title=order.title,
            description=order.description,
            amount=order.amount,
            status="pending",
        )
        session.add(new_order)

        try:
            session.commit()
        except IntegrityError:
            logger.exception("Database error while creating order")
            raise HTTPException(
                status_code=409,
                detail="Could not create order",
            )

        logger.info("Order created successfully: %s", new_order.id)

        return {
            "id": new_order.id,
            "message": "Order created successfully",
        }


def crud_get_orders():
    with get_session() as session:
        orders = session.scalars(
            select(Order).order_by(Order.id.desc())
        ).all()

        return [_order_to_dict(order) for order in orders]


def crud_get_order(order_id: int):
    with get_session() as session:
        return _order_to_dict(_get_order_or_404(session, order_id))


def crud_update_order(order_id: int, order):
    with get_session() as session:
        db_order = _get_order_or_404(session, order_id)
        changes = order.model_dump(exclude_none=True)

        if not changes:
            logger.warning("No order fields provided for update")
            raise HTTPException(
                status_code=400,
                detail="No fields to update",
            )

        for field, value in changes.items():
            setattr(db_order, field, value)

        try:
            session.commit()
        except IntegrityError:
            logger.exception("Database error while updating order")
            raise HTTPException(
                status_code=409,
                detail="Could not update order",
            )

        logger.info("Order updated successfully: %s", order_id)

        return {
            "message": "Order updated successfully",
        }


def crud_update_order_status(order_id: int, status: str):
    if status not in VALID_ORDER_STATUSES:
        raise HTTPException(
            status_code=400,
            detail="Invalid order status",
        )

    with get_session() as session:
        _get_order_or_404(session, order_id).status = status
        session.commit()

    logger.info(
        "Order status updated successfully: %s -> %s",
        order_id,
        status,
    )

    return {
        "message": "Order status updated successfully",
    }


def crud_delete_order(order_id: int):
    with get_session() as session:
        session.delete(_get_order_or_404(session, order_id))
        session.commit()

    logger.info("Order deleted successfully: %s", order_id)

    return {
        "message": "Order deleted successfully",
    }


def crud_search_order(
    title: str = None,
    status: str = None,
    limit: int = 5,
    offset: int = 0,
):
    query = select(Order)

    if title:
        query = query.where(Order.title.like(f"%{title}%"))

    if status:
        if status not in VALID_ORDER_STATUSES:
            raise HTTPException(
                status_code=400,
                detail="Invalid order status",
            )

        query = query.where(Order.status == status)

    query = query.order_by(Order.id.desc()).limit(limit).offset(offset)

    with get_session() as session:
        orders = session.scalars(query).all()

        return [_order_to_dict(order) for order in orders]
