from pydantic import BaseModel, EmailStr, Field
from typing import Literal


# -------------------------
# Users
# -------------------------

class ResponseLogin(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class CreateUser(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class ResponseUser(BaseModel):
    name: str
    email: EmailStr
    created_at: str


class UpdateUser(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=3,
        max_length=100,
    )
    email: EmailStr | None = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class ResetPassword(BaseModel):
    token: str = Field(min_length=1)
    new_password: str = Field(
        min_length=8,
        max_length=128,
    )


# -------------------------
# Customers
# -------------------------

class CreateCustomer(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=30)
    company: str = Field(min_length=2, max_length=100)


class UpdateCustomer(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=3,
        max_length=100,
    )
    email: EmailStr | None = None
    phone: str | None = Field(
        default=None,
        min_length=10,
        max_length=30,
    )
    company: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
    )
    status: Literal[
        "lead",
        "active",
        "inactive",
    ] | None = None


# -------------------------
# Orders
# -------------------------

class CreateOrder(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=3, max_length=1000)
    amount: float = Field(ge=0)


class ResponseOrders(BaseModel):
    id: int
    customer_id: int
    title: str
    description: str
    amount: float
    status: Literal[
        "pending",
        "processing",
        "completed",
        "cancelled",
    ]
    created_at: str


class UpdateOrder(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=3,
        max_length=150,
    )
    description: str | None = Field(
        default=None,
        min_length=3,
        max_length=1000,
    )
    amount: float | None = Field(
        default=None,
        ge=0,
    )