import os
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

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
from app.database import get_connection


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
async def search_customers(
    name: str = None,
    email: str = None,
    status: str = None,
    limit: int = 5,
    offset: int = 0,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return crud_search_costomer(
        name=name,
        email=email,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get("/file/{customer_id}")
async def get_file(
    customer_id: int,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return crud_get_file(customer_id)


@router.post("/")
async def create_customers(
    customer: CreateCustomer,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
):
    create_customer(customer)

    return {
        "message": "Customer created successfully",
    }


@router.get("/")
async def get_all_customers(
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return get_customers()


@router.get("/{customer_id}")
async def get_customer(
    customer_id: int,
    current_user=Depends(
        require_admin(["admin", "sales", "support"])
    ),
):
    return get_customer_by_id(customer_id)


@router.patch("/{customer_id}")
async def update_customer_by_id(
    customer_id: int,
    customer: UpdateCustomer,
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
):
    return update_customer(customer_id, customer)


@router.delete("/{customer_id}")
async def delete_customer_by_id(
    customer_id: int,
    current_user=Depends(
        require_admin(["admin"])
    ),
):
    return delete_customer(customer_id)


@router.post("/{customer_id}/file")
async def upload_file(
    customer_id: int,
    file: UploadFile = File(...),
    current_user=Depends(
        require_admin(["admin", "sales"])
    ),
):
    conn = None
    file_path = None

    try:
        # Validate MIME type.
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(
                status_code=415,
                detail="Only PNG and JPEG images are allowed",
            )

        conn = get_connection()
        cursor = conn.cursor()

        # Check that the customer exists.
        cursor.execute(
            "SELECT id, file FROM customers WHERE id=?",
            (customer_id,),
        )

        row = cursor.fetchone()

        if row is None:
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
        cursor.execute(
            """
            UPDATE customers
            SET file=?
            WHERE id=?
            """,
            (file_path, customer_id),
        )

        conn.commit()

        # Delete the old file only after the database update succeeds.
        old_file = row[1]

        if old_file and old_file != file_path:
            if os.path.isfile(old_file):
                os.remove(old_file)

        return {
            "message": "File uploaded successfully",
        }

    except HTTPException:
        raise

    except OSError:
        if file_path and os.path.isfile(file_path):
            os.remove(file_path)

        if conn is not None:
            conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not save file",
        )

    except Exception:
        if file_path and os.path.isfile(file_path):
            os.remove(file_path)

        if conn is not None:
            conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="An error occurred while uploading the file",
        )

    finally:
        if conn is not None:
            conn.close()