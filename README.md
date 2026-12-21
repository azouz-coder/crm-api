# CRM API

A RESTful CRM API built with FastAPI, SQLAlchemy, and PostgreSQL.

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
- Customer file uploads with persistent storage
- Rate limiting on login and password reset
- PostgreSQL database with SQLAlchemy ORM and Alembic migrations
- Docker and Docker Compose
- Application logging
- Automated tests with pytest

## User Roles

The API supports three user roles.

### Admin

- Create, view, update, and delete users
- Change user roles
- Full access to customers and orders

### Sales

- Create and update customers
- Create and update orders
- View customers and orders

### Support

- View customers and orders
- Update order status

## Tech Stack

| Area | Technology |
| --- | --- |
| Language | Python |
| Framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Validation | Pydantic |
| Authentication | JWT |
| Password hashing | Passlib and bcrypt |
| Email service | Resend |
| Containerization | Docker and Docker Compose |
| Testing | pytest |
| Environment management | python-dotenv |

## Live Deployment

The CRM API is deployed on Railway.

- API base URL: <https://crm-api-production-9dd506e4.up.railway.app>
- Interactive API documentation: <https://crm-api-production-9dd506e4.up.railway.app/docs>

The deployed application has been tested, including its core API operations.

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
│   ├── rate_limit.py
│   ├── schema.py
│   ├── security_password.py
│   ├── send_email.py
│   ├── storage.py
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
│   ├── test_rate_limit.py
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
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/azouz-coder/crm-api.git
cd crm-api
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## Environment Variables

Create a `.env` file based on `.env.example` and configure the required variables:

```env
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
```

Use your actual PostgreSQL and email configuration.

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Used for signing authentication tokens |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL connection |
| `RESEND_API_KEY` | Resend API key for sending emails |
| `EMAIL_FROM` | Sender email address |
| `BASE_URL` | Base URL used to build email links |
| `STORAGE_DIR` | Folder where uploaded files are stored |
| `RATE_LIMIT_ENABLED` | Optional. Set to `false` to turn rate limiting off |

> [!WARNING]
> Never commit your real `.env` file, API keys, passwords, or other credentials to GitHub.

## File Storage

Uploaded files (customer images) are saved under `STORAGE_DIR`, in its `uploads` folder. The database keeps only the path relative to `STORAGE_DIR`, for example `uploads/<id>.jpg`.

Uploads are read in chunks and refused with `413` as soon as they pass 5 MB.

## Database and Migrations

Start PostgreSQL locally or with Docker Compose.

To start only the database service:

```bash
docker compose up -d db
```

Apply database migrations:

```bash
alembic upgrade head
```

Alembic manages database schema changes. After deploying a version that adds a migration, run `alembic upgrade head` against the production database.

## Running the API

Start the development server:

```bash
uvicorn app.main:app --reload
```

Or run the application with Docker Compose:

```bash
docker compose up --build
```

The local API is available at <http://127.0.0.1:8000>, and the interactive documentation at <http://127.0.0.1:8000/docs>.

## Deployment on Railway

1. Add a PostgreSQL database to the project and connect it to the API service through environment variables.
2. Add a **Volume** to the API service and mount it at `/data`.
3. Add the variable `STORAGE_DIR=/data` to the API service. The filesystem of a Railway service is deleted on every deploy, so without a Volume the uploaded files are lost.
4. Set the **Pre-deploy Command** to `alembic upgrade head` so migrations run before each deploy.
5. Start the app with the `PORT` that Railway provides, and make sure the public domain's target port is the same port:

   ```bash
   sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"
   ```

The `--proxy-headers` options let the rate limiter see the real client IP behind the Railway proxy.

Files uploaded before the Volume existed are lost, and their records point to missing files. The API answers `404` for them until a new file is uploaded.

## Testing

Run the complete test suite:

```bash
python -m pytest -v
```

The tests use SQLAlchemy with a temporary database file, so a PostgreSQL server is not required for the default test configuration.

To run the tests against PostgreSQL, create an empty test database and configure `TEST_DATABASE_URL` according to the test configuration.

The test suite covers:

- Authentication and authorization
- Login and access tokens
- Refresh token rotation and revocation
- Email verification
- Password reset
- Rate limiting
- Customer management
- Order management
- File uploads
- Role-based permissions

## Database

The application uses PostgreSQL through SQLAlchemy. The database module (`app/database.py`) provides:

- The SQLAlchemy engine
- `SessionLocal`
- The database session dependency `get_db`

## Security

- Password hashing with bcrypt
- JWT access tokens
- Refresh token hashing, expiration, and revocation
- Expiring email verification and password reset tokens
- Access tokens are cancelled after a password reset (`users.token_version`)
- Role-based authorization
- Input validation with Pydantic
- Environment variables for sensitive configuration
- Rate limiting on login, forgot password, and reset password. The counters are kept in memory, per process, so they reset when the server restarts and are not shared between replicas.
- Uploads are refused as soon as they pass 5 MB

## API Documentation

FastAPI generates interactive API documentation automatically.

- Local: <http://127.0.0.1:8000/docs>
- Production: <https://crm-api-production-9dd506e4.up.railway.app/docs>

## Project Status

This is a completed backend portfolio project built to practice:

- REST API development
- Authentication and authorization
- Relational database management
- Database migrations
- Automated testing
- Docker-based development
- Cloud deployment

The application has been deployed and its core functionality has been tested.

It is also a foundation for the next learning stage: automation workflows and AI-powered applications.
