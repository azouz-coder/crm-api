import os

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.crud_customers import (
    create_customer,
    crud_get_file,
    crud_search_costomer,
    delete_customer,
    get_customer_by_id,
    get_customers,
    update_customer,
)
from app.schema import CreateCustomer, UpdateCustomer
from app.tokens import require_admin
from app.database import get_db
from app.logger import logger
from app.models import Customer
from app.storage import new_upload_path, remove_stored_file


router = APIRouter(
    prefix="/customers",
    tags=["Customers"],
)


ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
}

MAX_FILE_SIZE = 5 * 1024 * 1024

# The file is read in small pieces so that an oversized upload is rejected
# as soon as it passes the limit, not after it was all loaded in memory.
READ_CHUNK_SIZE = 64 * 1024


async def read_limited(
    file: UploadFile,
    max_size: int = MAX_FILE_SIZE,
    already_read: bytes = b"",
) -> bytes:
    content = bytearray(already_read)

    if len(content) > max_size:
        raise HTTPException(
            status_code=413,
            detail="File is too large. Maximum size is 5 MB",
        )

    while True:
        chunk = await file.read(READ_CHUNK_SIZE)

        if not chunk:
            break

        content.extend(chunk)

        if len(content) > max_size:
            raise HTTPException(
                status_code=413,
                detail="File is too large. Maximum size is 5 MB",
            )

    return bytes(content)


@router.get("/search")
def search_customers(
    name: str = None,
    email: str = None,
    status: str = None,
    limit: int = Query(5, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return crud_search_costomer(
        db=db,
        name=name,
        email=email,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get("/file/{customer_id}")
def get_file(
    customer_id: int,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return crud_get_file(customer_id, db)


@router.post("/")
def create_customers(
    customer: CreateCustomer,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
    db: Session = Depends(get_db),
):
    create_customer(customer, db)

    return {
        "message": "Customer created successfully",
    }


@router.get("/")
def get_all_customers(
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return get_customers(db)


@router.get("/{customer_id}")
def get_customer(
    customer_id: int,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
    db: Session = Depends(get_db),
):
    return get_customer_by_id(customer_id, db)


@router.patch("/{customer_id}")
def update_customer_by_id(
    customer_id: int,
    customer: UpdateCustomer,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
    db: Session = Depends(get_db),
):
    return update_customer(customer_id, customer, db)


@router.delete("/{customer_id}")
def delete_customer_by_id(
    customer_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
    db: Session = Depends(get_db),
):
    return delete_customer(customer_id, db)


@router.post("/{customer_id}/file")
async def upload_file(
    customer_id: int,
    file: UploadFile = File(...),
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
    db: Session = Depends(get_db),
):
    relative_path = None
    full_path = None
    old_file = None

    try:
        # Validate MIME type.
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(
                status_code=415,
                detail="Only PNG and JPEG images are allowed",
            )

        # Check that the customer exists.
        customer = db.get(Customer, customer_id)

        if customer is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found",
            )

        # Read the first bytes for signature validation.
        header = await file.read(8)

        jpeg_signature = b"\xff\xd8\xff"
        png_signature = b"\x89PNG\r\n\x1a\n"

        if (
            file.content_type == "image/png"
            and header != png_signature
        ):
            raise HTTPException(
                status_code=415,
                detail="Invalid PNG file",
            )

        if (
            file.content_type == "image/jpeg"
            and header[:3] != jpeg_signature
        ):
            raise HTTPException(
                status_code=415,
                detail="Invalid JPEG file",
            )

        # Read the rest in chunks. It stops with 413 as soon as the
        # file is bigger than the limit.
        content = await read_limited(file, already_read=header)

        extension = ALLOWED_IMAGE_TYPES[file.content_type]

        relative_path, full_path = new_upload_path(extension)

        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        # Save the new file.
        with open(full_path, "wb") as output_file:
            output_file.write(content)

        # Update the database.
        old_file = customer.file
        customer.file = relative_path
        db.commit()

    except HTTPException:
        raise

    except OSError:
        db.rollback()

        if full_path and os.path.isfile(full_path):
            os.remove(full_path)

        logger.exception("Could not save the uploaded file")

        raise HTTPException(
            status_code=500,
            detail="Could not save file",
        )

    except Exception:
        db.rollback()

        if full_path and os.path.isfile(full_path):
            os.remove(full_path)

        logger.exception("Unexpected error while uploading a file")

        raise HTTPException(
            status_code=500,
            detail="An error occurred while uploading the file",
        )

    # Delete the old file only after the database update succeeds.
    # A failure here must not remove the new file.
    if old_file and old_file != relative_path:
        remove_stored_file(old_file)

    return {
        "message": "File uploaded successfully",
    }
