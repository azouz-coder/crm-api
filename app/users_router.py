from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.crud_users import (
    create_user,
    crud_delete_user_with_id,
    crud_get_user_id,
    crud_get_users,
    crud_update_role,
    crud_update_user_with_id,
    get_me_user,
)
from app.email_verification import (
    get_verification,
    verification_email,
)
from app.login import login
from app.password_reset import (
    forgot_password,
    password_reset,
)
from app.schema import (
    CreateUser,
    ResetPassword,
    ResponseLogin,
    ResponseUser,
    UpdateUser,
)
from app.send_email import (
    send_password_reset,
    send_verification_email,
)
from app.security_password import auth2_scheme
from app.tokens import (
    create_access_token,
    create_refresh_token,
    require_admin,
    revoked_token,
    verify_refresh_token,
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.post("/", status_code=201)
async def create_users(
    user: CreateUser,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    user_id = create_user(user)

    token = verification_email(user_id)

    email_sent = send_verification_email(
        user.email,
        token,
    )

    if not email_sent:
        return {
            "message": (
                "User created successfully, "
                "but the verification email could not be sent."
            )
        }

    return {
        "message": "User created successfully.",
    }


@router.get("/verify/{token}")
async def verify_email(token: str):
    return get_verification(token)


@router.post("/forgot_password")
async def forgot_passwords(email: str):
    token = forgot_password(email)

    email_sent = send_password_reset(
        email,
        token,
    )

    if not email_sent:
        return {
            "message": "Could not send password reset email.",
        }

    return {
        "message": (
            "Password reset instructions "
            "have been sent to your email."
        ),
    }


@router.post("/reset_password")
async def reset_passwords(
    reset: ResetPassword,
):
    return password_reset(reset)


@router.post(
    "/login",
    response_model=ResponseLogin,
)
async def user_login(
    data: OAuth2PasswordRequestForm = Depends(),
):
    return login(data)


@router.get(
    "/me",
    response_model=ResponseUser,
)
async def get_me(
    token: str = Depends(auth2_scheme),
):
    return get_me_user(token)


@router.post(
    "/refresh",
    response_model=ResponseLogin,
)
async def refresh_token(
    refresh_token: str,
):
    row = verify_refresh_token(refresh_token)

    new_access = create_access_token(
        data={
            "sub": str(row[1]),
        }
    )

    new_refresh = create_refresh_token(
        row[1]
    )[0]

    revoked_token(refresh_token)

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "Bearer",
    }


@router.get(
    "/",
    response_model=list[ResponseUser],
)
async def read_users(
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return crud_get_users()


@router.get(
    "/{user_id}",
    response_model=ResponseUser,
)
async def read_user(
    user_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return crud_get_user_id(user_id)


@router.put(
    "/{user_id}",
)
async def updated_user(
    user_id: int,
    user: UpdateUser,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return crud_update_user_with_id(
        user_id,
        user,
    )


@router.put(
    "/role/{user_id}",
)
async def update_role(
    user_id: int,
    role: str,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return crud_update_role(
        user_id,
        role,
    )


@router.delete(
    "/{user_id}",
)
async def deleted_user(
    user_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return crud_delete_user_with_id(
        user_id
    )