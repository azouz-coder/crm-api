import os

from fastapi import HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import get_session
from app.logger import logger
from app.models import Customer


def _customer_to_dict(customer: Customer) -> dict:
    return {
        "id": customer.id,
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "company": customer.company,
        "status": customer.status,
        "created_at": customer.created_at,
    }


def _get_customer_or_404(session, customer_id: int) -> Customer:
    customer = session.get(Customer, customer_id)

    if customer is None:
        logger.warning("Customer id not found")
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    return customer


def create_customer(customer):
    with get_session() as session:
        existing = session.scalar(
            select(Customer.id).where(Customer.email == customer.email)
        )

        if existing is not None:
            logger.warning("Customer email already exists")
            raise HTTPException(
                status_code=409,
                detail="Customer already exists"
            )

        session.add(
            Customer(
                name=customer.name,
                email=customer.email,
                phone=customer.phone,
                company=customer.company,
                status="active",
            )
        )

        try:
            session.commit()
        except IntegrityError:
            logger.warning("Customer creation violated a database constraint")
            raise HTTPException(
                status_code=409,
                detail="Customer already exists"
            )

        logger.info("Customer created successfully")


def get_customers():
    with get_session() as session:
        customers = session.scalars(select(Customer)).all()

        return [_customer_to_dict(customer) for customer in customers]


def get_customer_by_id(customer_id: int):
    with get_session() as session:
        return _customer_to_dict(
            _get_customer_or_404(session, customer_id)
        )


def update_customer(customer_id: int, customer):
    with get_session() as session:
        db_customer = _get_customer_or_404(session, customer_id)

        if customer.email is not None:
            other = session.scalar(
                select(Customer.id).where(
                    Customer.email == customer.email,
                    Customer.id != customer_id,
                )
            )

            if other is not None:
                logger.warning("Customer email already exists")
                raise HTTPException(
                    status_code=409,
                    detail="Customer email already exists"
                )

        changes = customer.model_dump(exclude_none=True)

        if not changes:
            logger.warning("No customer fields provided for update")
            raise HTTPException(
                status_code=400,
                detail="No fields to update"
            )

        for field, value in changes.items():
            setattr(db_customer, field, value)

        try:
            session.commit()
        except IntegrityError:
            logger.warning("Customer update violated a database constraint")
            raise HTTPException(
                status_code=409,
                detail="Customer update conflicts with existing data"
            )

        logger.info("Customer updated successfully")

        return {
            "message": "Customer updated successfully"
        }


def delete_customer(customer_id: int):
    with get_session() as session:
        customer = _get_customer_or_404(session, customer_id)
        file_path = customer.file

        session.delete(customer)
        session.commit()

    # Remove the uploaded file only after the database delete succeeds.
    if file_path and os.path.isfile(file_path):
        try:
            os.remove(file_path)
        except OSError:
            logger.exception("Could not delete customer file")

    logger.info("Customer deleted successfully")

    return {
        "message": "Customer deleted successfully"
    }


def crud_search_costomer(
    name: str = None,
    email: str = None,
    status: str = None,
    limit: int = 5,
    offset: int = 0
):
    query = select(Customer)

    if name:
        query = query.where(Customer.name.like(f"%{name}%"))

    if email:
        query = query.where(Customer.email == email)

    if status:
        query = query.where(Customer.status == status)

    query = query.order_by(Customer.id.desc()).limit(limit).offset(offset)

    with get_session() as session:
        customers = session.scalars(query).all()

        return [_customer_to_dict(customer) for customer in customers]


def crud_get_file(customer_id: int):
    with get_session() as session:
        path = _get_customer_or_404(session, customer_id).file

    if path is None:
        logger.warning("Customer file not found")
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    if not os.path.isfile(path):
        logger.error("Customer file is missing from storage")
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    return FileResponse(path)
