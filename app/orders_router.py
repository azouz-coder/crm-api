from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.crud_orders import (
    create_order,
    crud_delete_order,
    crud_get_order,
    crud_get_orders,
    crud_search_order,
    crud_update_order,
    crud_update_order_status,
)
from app.schema import CreateOrder, ResponseOrders, UpdateOrder
from app.tokens import require_admin


router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


@router.get(
    "/search",
    response_model=list[ResponseOrders],
)
def search_orders(
    title: str = None,
    status: str = None,
    limit: int = Query(5, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return crud_search_order(
        db=db,
        title=title,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.post("/{customer_id}")
def create_orders(
    customer_id: int,
    order: CreateOrder,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
    db: Session = Depends(get_db),
):
    return create_order(
        customer_id=customer_id,
        order=order,
        db=db,
    )


@router.get(
    "/",
    response_model=list[ResponseOrders],
)
def read_orders(
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return crud_get_orders(db)


@router.get(
    "/{order_id}",
    response_model=ResponseOrders,
)
def read_order(
    order_id: int,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return crud_get_order(order_id, db)


@router.put("/{order_id}")
def update_order(
    order_id: int,
    order: UpdateOrder,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
    db: Session = Depends(get_db),
):
    return crud_update_order(
        order_id=order_id,
        order=order,
        db=db,
    )


@router.patch("/{order_id}/status")
def update_order_status(
    order_id: int,
    status: str,
    current_user=Depends(
        require_admin(["admin", "support"])
    ),
    db: Session = Depends(get_db),
):
    return crud_update_order_status(
        order_id=order_id,
        status=status,
        db=db,
    )


@router.delete("/{order_id}")
def delete_order(
    order_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return crud_delete_order(order_id, db)