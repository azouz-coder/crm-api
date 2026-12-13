import os
import uuid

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


router = APIRouter(
    prefix="/customers",
    tags=["Customers"],
)


ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
}

MAX_FILE_SIZE = 5 * 1024 * 1024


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
    file_path = None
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

        # Return to the beginning before reading the complete file.
        await file.seek(0)

        content = await file.read()

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File is too large. Maximum size is 5 MB",
            )

        extension = ALLOWED_IMAGE_TYPES[file.content_type]

        filename = f"{uuid.uuid4()}{extension}"
        file_path = os.path.join("uploads", filename)

        os.makedirs("uploads", exist_ok=True)

        # Save the new file.
        with open(file_path, "wb") as output_file:
            output_file.write(content)

        # Update the database.
        old_file = customer.file
        customer.file = file_path
        db.commit()

    except HTTPException:
        raise

    except OSError:
        db.rollback()

        if file_path and os.path.isfile(file_path):
            os.remove(file_path)

        raise HTTPException(
            status_code=500,
            detail="Could not save file",
        )

    except Exception:
        db.rollback()

        if file_path and os.path.isfile(file_path):
            os.remove(file_path)

        logger.exception("Unexpected error while uploading a file")

        raise HTTPException(
            status_code=500,
            detail="An error occurred while uploading the file",
        )

    # Delete the old file only after the database update succeeds.
    # A failure here must not remove the new file.
    if old_file and old_file != file_path and os.path.isfile(old_file):
        try:
            os.remove(old_file)
        except OSError:
            logger.exception("Could not delete the old file")

    return {
        "message": "File uploaded successfully",
    }
