CRM API

A RESTful CRM API built with FastAPI, SQLAlchemy, and PostgreSQL.

This project provides user authentication and role-based authorization, customer and order management, email verification, password reset, refresh tokens, file uploads, search, filtering, pagination, logging, and automated tests.

Features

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
- PostgreSQL database with SQLAlchemy ORM and Alembic migrations
- Docker and Docker Compose
- Application logging
- Automated tests with pytest

User Roles

The API supports three user roles:

Admin

- Create, view, update, and delete users
- Change user roles
- Full access to customers and orders

Sales

- Create and update customers
- Create and update orders
- View customers and orders

Support

- View customers and orders
- Update order status

Tech Stack

- Language: Python
- Framework: FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Migrations: Alembic
- Validation: Pydantic
- Authentication: JWT
- Password Hashing: Passlib and bcrypt
- Email Service: Resend
- Containerization: Docker and Docker Compose
- Testing: pytest
- Environment Management: python-dotenv

Live Deployment

The CRM API is deployed on Railway.

- API Base URL: https://crm-api-production-9dd506e4.up.railway.app
- Interactive API Documentation: https://crm-api-production-9dd506e4.up.railway.app/docs

The deployed application has been tested, including its core API operations.

Project Structure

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
│   ├── conftest.py
│   ├── test_authentication_authorization.py
│   ├── test_customers.py
│   ├── test_email_verification.py
│   ├── test_file_uploads.py
│   ├── test_orders.py
│   ├── test_password_reset.py
│   └── test_refresh_token.py
│
├── alembic/
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── requirements.txt
└── README.md

Installation

1. Clone the repository

git clone https://github.com/azouz-coder/crm-api.git
cd crm-api

2. Create a virtual environment

python -m venv .venv

Activate it on Windows:

.venv\Scripts\Activate.ps1

3. Install dependencies

pip install -r requirements.txt

Environment Variables

Create a ".env" file based on ".env.example" and configure the required environment variables:

SECRET_KEY=your_secret_key

DB_HOST=localhost
DB_PORT=5432
DB_NAME=crm_db
DB_USER=postgres
DB_PASSWORD=your_password

RESEND_API_KEY=your_resend_api_key
EMAIL_FROM=your_verified_sender
BASE_URL=http://localhost:8000

STORAGE_DIR=storage

Use your actual PostgreSQL and email configuration.

Uploaded files (customer images) are saved under STORAGE_DIR, in its "uploads" folder. The database keeps only the path relative to STORAGE_DIR, for example "uploads/<id>.jpg".

Persistent storage on Railway

The filesystem of a Railway service is deleted on every deploy, so uploads need a Volume:

1. In the Railway project, add a Volume to the API service and mount it at /data.
2. Add the variable STORAGE_DIR=/data to the API service.
3. Redeploy. Files uploaded after this stay between deploys.

Files uploaded before the Volume existed are already lost, and their records point to files that are missing. The API answers 404 for them until a new file is uploaded.

After deploying a version that adds a migration, run "alembic upgrade head" against the production database.

Rate limits (login, forgot password, reset password) are kept in memory, per process, and reset when the server restarts. The Dockerfile starts uvicorn with "--proxy-headers --forwarded-allow-ips *" so they see the real client IP behind the Railway proxy; if the start command is set in the Railway dashboard, use the same options there. Set RATE_LIMIT_ENABLED=false to turn the limits off.

Never commit your real ".env" file, API keys, passwords, or other credentials to GitHub.

Database and Migrations

Start PostgreSQL locally or using Docker Compose.

To start only the database service:

docker compose up -d db

Apply database migrations:

alembic upgrade head

Alembic manages database schema changes and migrations.

Running the API

Start the development server:

uvicorn app.main:app --reload

Or run the application using Docker Compose:

docker compose up --build

The local API will be available at:

http://127.0.0.1:8000

Interactive API documentation:

http://127.0.0.1:8000/docs

Testing

Run the complete test suite:

python -m pytest -v

The tests use SQLAlchemy with a temporary database file, so a PostgreSQL server is not required for the default test configuration.

To run tests against PostgreSQL, create an empty test database and configure "TEST_DATABASE_URL" according to the test configuration.

The test suite covers:

- Authentication and authorization
- Login and access tokens
- Refresh token rotation and revocation
- Email verification
- Password reset
- Customer management
- Order management
- File uploads
- Role-based permissions

Database

The application uses PostgreSQL through SQLAlchemy.

The database module ("app/database.py") provides:

- SQLAlchemy engine
- SessionLocal
- Database session dependency ("get_db")

Database schema changes are managed through Alembic migrations.

Security

The project implements several security mechanisms:

- Password hashing with bcrypt
- JWT access tokens
- Refresh token hashing
- Refresh token expiration
- Refresh token revocation
- Expiring email verification tokens
- Expiring password reset tokens
- Role-based authorization
- Input validation with Pydantic
- Environment variables for sensitive configuration
- Rate limiting on login, forgot password, and reset password (in memory, per process)
- Access tokens are cancelled after a password reset (users.token_version)
- Uploads are read in chunks and refused as soon as they pass 5 MB

API Documentation

FastAPI automatically generates interactive API documentation.

You can explore and test the available endpoints through:

- Local: http://127.0.0.1:8000/docs
- Production: https://crm-api-production-9dd506e4.up.railway.app/docs

Project Status

This is a completed backend portfolio project built to demonstrate practical skills in:

- REST API development
- Authentication and authorization
- Relational database management
- Database migrations
- Automated testing
- Docker-based development
- Cloud deployment

The application has been deployed and its core functionality has been tested.

This project provides a foundation for developing larger backend systems, automation workflows, and AI-powered applications.
