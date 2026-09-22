from fastapi import APIRouter, Depends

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
async def search_orders(
    title: str = None,
    status: str = None,
    limit: int = 5,
    offset: int = 0,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return crud_search_order(
        title=title,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.post("/{customer_id}")
async def create_orders(
    customer_id: int,
    order: CreateOrder,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
):
    return create_order(
        customer_id=customer_id,
        order=order,
    )


@router.get(
    "/",
    response_model=list[ResponseOrders],
)
async def read_orders(
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return crud_get_orders()


@router.get(
    "/{order_id}",
    response_model=ResponseOrders,
)
async def read_order(
    order_id: int,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return crud_get_order(order_id)


@router.put("/{order_id}")
async def update_order(
    order_id: int,
    order: UpdateOrder,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
):
    return crud_update_order(
        order_id=order_id,
        order=order,
    )


@router.patch("/{order_id}/status")
async def update_order_status(
    order_id: int,
    status: str,
    current_user=Depends(
        require_admin(["admin", "support"])
    ),
):
    return crud_update_order_status(
        order_id=order_id,
        status=status,
    )


@router.delete("/{order_id}")
async def delete_order(
    order_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return crud_delete_order(order_id)