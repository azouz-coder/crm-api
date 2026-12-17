from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db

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
    RefreshRequest,
    ResetPassword,
    ResponseLogin,
    ResponseUser,
    UpdateUser,
)
from app.send_email import (
    send_password_reset_email,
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
def create_users(
    user: CreateUser,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    user_id = create_user(user, db)

    token = verification_email(user_id, db)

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

@router.post("/register", status_code=201)
def create_users(
    user: CreateUser,
    db: Session = Depends(get_db),
):
    user_id = create_user(user, db)

    token = verification_email(user_id, db)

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
def verify_email(
    token: str,
    db: Session = Depends(get_db),
):
    return get_verification(token, db)


@router.post("/forgot_password")
def forgot_passwords(
    email: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    token = forgot_password(email, db)

    if token is not None:
        background_tasks.add_task(
            send_password_reset_email,
            email,
            token,
        )

    # Same reply for every email, so nobody can discover accounts.
    return {
        "message": (
            "If this account exists, password reset "
            "instructions will be sent to its email."
        ),
    }


RESET_PASSWORD_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reset password</title>
</head>
<body>
<h1>Reset password</h1>
<form id="form">
<label>New password <input id="password" type="password" minlength="8" maxlength="128" required></label>
<button type="submit">Change password</button>
</form>
<p id="message"></p>
<script>
const token = new URLSearchParams(location.hash.slice(1)).get("token");
document.getElementById("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const response = await fetch("reset_password", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({token: token, new_password: document.getElementById("password").value})
  });
  document.getElementById("message").textContent = response.ok
    ? "Password changed successfully."
    : "Could not change the password. Request a new link.";
});
</script>
</body>
</html>
"""


@router.get("/reset_password", response_class=HTMLResponse)
def reset_password_page():
    return RESET_PASSWORD_PAGE


@router.post("/reset_password")
def reset_passwords(
    reset: ResetPassword,
    db: Session = Depends(get_db),
):
    return password_reset(reset, db)


@router.post(
    "/login",
    response_model=ResponseLogin,
)
def user_login(
    data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    return login(data, db)


@router.get(
    "/me",
    response_model=ResponseUser,
)
def get_me(
    token: str = Depends(auth2_scheme),
    db: Session = Depends(get_db),
):
    return get_me_user(token, db)


@router.post(
    "/refresh",
    response_model=ResponseLogin,
)
def refresh_token(
    data: RefreshRequest,
    db: Session = Depends(get_db),
):
    row = verify_refresh_token(data.refresh_token, db)
    user_id = row.user_id

    # Revoke first, so the same token cannot be used twice.
    revoked_token(data.refresh_token, db)

    new_access = create_access_token(
        data={
            "sub": str(user_id),
        }
    )

    new_refresh = create_refresh_token(
        user_id,
        db,
    )[0]

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "Bearer",
    }


@router.get(
    "/",
    response_model=list[ResponseUser],
)
def read_users(
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return crud_get_users(db)


@router.post("/{user_id}/resend_verification")
def resend_verification(
    user_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    user = crud_get_user_id(user_id, db)
    token = verification_email(user_id, db)

    if not send_verification_email(user["email"], token):
        return {
            "message": "The verification email could not be sent.",
        }

    return {
        "message": "Verification email sent.",
    }


@router.get(
    "/{user_id}",
    response_model=ResponseUser,
)
def read_user(
    user_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return crud_get_user_id(user_id, db)


@router.put(
    "/{user_id}",
)
def updated_user(
    user_id: int,
    user: UpdateUser,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return crud_update_user_with_id(
        user_id,
        user,
        db,
    )


@router.put(
    "/role/{user_id}",
)
def update_role(
    user_id: int,
    role: str,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return crud_update_role(
        user_id,
        role,
        db,
    )


@router.delete(
    "/{user_id}",
)
def deleted_user(
    user_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return crud_delete_user_with_id(
        user_id,
        db,
    )
