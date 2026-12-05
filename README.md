# FastAPI Backend

## Run in development with Docker Compose

Requirements: Docker Desktop with Docker Compose.

From the `backend` directory, copy the example environment file if you do not
already have a local `.env`, then build and start both services:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
```

Compose applies the Alembic migrations before starting FastAPI. The API source
directory is mounted into the container and Uvicorn watches `app/`. After
editing Python files, the API reloads automatically; you do not need to start
FastAPI separately or rebuild the image. You can run `docker compose up -d` to
ensure both services are started.

Rebuild only when changing dependencies in `requirements.txt` or the
`Dockerfile`:

```powershell
docker compose up --build -d
```

Check that both services are running and that the API can reach PostgreSQL:

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8000/health
```

The health endpoint should return `status: ok` and `database: connected`.
Interactive API documentation is available at `http://localhost:8000/docs`.

Useful commands:

```powershell
docker compose logs -f api
docker compose logs -f db
docker compose down
```

PostgreSQL data is stored in the `postgres_data` Docker volume and is preserved
by `docker compose down`. To remove the database and all its data as well, run
`docker compose down -v`.

## Database schema

The models use PostgreSQL and PostGIS. Compose starts the PostGIS database, but
the initial migration currently creates the phone-authentication tables only.
Other model tables still need their own migrations before their features can
use the database. The `/health` endpoint only checks that PostgreSQL is
reachable.

## Customer authentication

The customer registration form requests full name, Vietnamese mobile number,
and a password (minimum 12 characters). The API hashes passwords with Argon2.
Login verifies phone/password and then requires an OTP challenge. Access JWTs
expire after 15 minutes; refresh JWTs are rotated and stored in an HttpOnly
cookie.

Available routes:

- `POST /api/v1/auth/register/request-otp` — create a registration challenge.
- `POST /api/v1/auth/login/request-otp` — verify credentials and create a login
  challenge.
- `POST /api/v1/auth/verify-otp` — consume a challenge and return an access
  token.
- `POST /api/v1/auth/refresh` — rotate the refresh cookie and return a new
  access token.
- `POST /api/v1/auth/logout` — revoke the refresh session.
- `GET /api/v1/auth/me` — return the authenticated customer profile.

In the local development environment only, the OTP is fixed at `3636` and the
FE pre-fills it. `AUTH_TEST_OTP_ENABLED` is rejected when `APP_ENV=production`.
Do not expose the development configuration to the internet; integrate an SMS
provider and disable the test OTP before deployment. The API rate limiter uses
in-memory storage by default, so configure shared Redis-backed rate limiting
before running multiple production API workers.

## Run the API locally

Install the requirements in a Python virtual environment, start PostgreSQL,
set the environment variables from `.env.example`, apply migrations, then run:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

The FE development server proxies `/api/v1` to `http://127.0.0.1:8000`.
