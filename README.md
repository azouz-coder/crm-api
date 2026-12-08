# CRM API

A RESTful CRM API built with FastAPI, SQLAlchemy and SQLite.

This project provides user authentication and role-based authorization, customer and order management, email verification, password reset, refresh tokens, file uploads, search, filtering, pagination, logging, and automated tests.

## Features

- JWT access tokens
- Refresh tokens with rotation and revocation
- Password hashing with bcrypt
- Email verification
- Password reset with expiring tokens
- Role-based authorization
- Customer management
- Order management
- Search and filtering
- Pagination
- Customer file uploads
- SQLite database
- Application logging
- Automated tests with pytest

## User Roles

The API has three roles:

### Admin

- Create users
- View users
- Update users
- Change user roles
- Delete users
- Full access to customers and orders

### Sales

- Create customers
- Update customers
- Create orders
- Update orders
- View customers and orders

### Support

- View customers
- View orders
- Update order status

## Tech Stack

- Python
- FastAPI
- SQLite
- SQLAlchemy
- Pydantic
- JWT
- Passlib
- bcrypt
- python-dotenv
- pytest

## Project Structure

```text
crm-api/
├── app/
│   ├── crud_customers.py
│   ├── crud_orders.py
│   ├── crud_users.py
│   ├── customers_router.py
│   ├── database.py
│   ├── email_verification.py
│   ├── logger.py
│   ├── login.py
│   ├── main.py
│   ├── models.py
│   ├── orders_router.py
│   ├── password_reset.py
│   ├── schema.py
│   ├── security_password.py
│   ├── send_email.py
│   ├── tokens.py
│   └── users_router.py
│
├── tests/
│   ├── test_authentication_authorization.py
│   ├── test_customers.py
│   ├── test_email_verification.py
│   ├── test_file_uploads.py
│   ├── test_orders.py
│   ├── test_password_reset.py
│   └── test_refresh_token.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
Installation
Clone the repository:
git clone <your-repository-url>
cd crm-api
Create a virtual environment:
python -m venv .venv
Activate it on Windows:
.venv\Scripts\Activate.ps1
Install the dependencies:
pip install -r requirements.txt
Environment Variables
Create a .env file in the project root.
Use .env.example as a template:
SECRET_KEY=your-secret-key-here

SMTP_HOST=smtp.example.com
SMTP_PORT=587
EMAIL=your-email@example.com
EMAIL_PASSWORD=your-email-password

RESET_PASSWORD_URL=http://localhost:8000/users/reset_password
VERIFY_EMAIL_URL=http://localhost:8000/users/verify
Never commit your real .env file or credentials to GitHub.
Running the API
Start the development server:
uvicorn app.main:app --reload
The API will be available at:
http://127.0.0.1:8000
Interactive API documentation:
http://127.0.0.1:8000/docs
Testing
Run the complete test suite:
python -m pytest -v
The test suite covers:
Authentication
Authorization
Login
Access tokens
Refresh tokens
Email verification
Password reset
Customers
Orders
File uploads
Role permissions
Database
The application uses SQLite through SQLAlchemy.
The database is created locally when the application initializes.
Database files are excluded from Git using .gitignore.
Security
The project includes:
Password hashing with bcrypt
JWT access tokens
Refresh token hashing
Refresh token expiration
Refresh token revocation
Expiring email verification tokens
Expiring password reset tokens
Role-based authorization
Input validation with Pydantic
Environment variables for secrets
Real credentials and environment files should never be committed to the repository.
API Documentation
When the application is running, FastAPI automatically provides interactive API documentation at:
http://127.0.0.1:8000/docs
Project Status
This project was built as a backend practice and portfolio project to apply authentication, authorization, database operations, API design, testing, and security concepts using FastAPI.
The current version uses SQLite.
Future projects/phases will cover technologies such as PostgreSQL, Alembic, Docker, deployment, and external automation integrations.