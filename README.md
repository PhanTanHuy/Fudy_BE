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
the migrations create the phone-authentication tables and the saved customer
cart and address tables. Other model tables still need their own migrations
before their features can use the database. The `/health` endpoint only checks
that PostgreSQL is reachable.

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

## Saved customer carts

- `GET /api/v1/cart` — load the signed-in customer's saved cart.
- `PUT /api/v1/cart` — replace that customer's saved cart after item changes.

Cart snapshots are associated with the authenticated user and survive browser
reloads and signing in on another device. Product prices and item details in
these snapshots are display data; checkout must validate products and prices
against the catalog on the server before creating an order.

## Customer delivery addresses

The address book belongs to the authenticated customer and is available at
checkout:

- `GET /api/v1/addresses` and `GET /api/v1/addresses/{id}` — list or read an
  address belonging to the current customer.
- `POST /api/v1/addresses` — add an address; the first address becomes default.
- `PUT /api/v1/addresses/{id}` — edit its label, recipient, phone, street,
  administrative detail, and delivery note.
- `PATCH /api/v1/addresses/{id}/default` — select the default delivery address.
- `DELETE /api/v1/addresses/{id}` — delete an address; deleting the default
  promotes another saved address when available.

The address form stores text addresses. Coordinates are nullable until a map
or geocoding feature is added.

## Admin portal

Administrators use `/admin/login` in the FE. Admin sign-in uses the same
password-plus-OTP flow as customer authentication, but the admin OTP endpoint
only issues a challenge to an active account with the `ADMIN` role. Admin API
requests require a valid access token and the current `ADMIN` role.

Create the first administrator from the backend directory after Compose has
applied migrations:

```powershell
docker compose exec api python -m app.cli create-admin
```

The CLI prompts for the administrator's name, Vietnamese phone number, and
password; it stores only an Argon2 password hash. Do not expose an admin
password or test OTP in shared environments. In development, the configured
fixed OTP can be used only when `AUTH_TEST_OTP_ENABLED=true`.

The admin portal provides a summary and searchable, paginated lists to review
and update customer account status, restaurant approval status, and driver
approval status. Administrative status changes are recorded in `admin_logs`. Restaurant and
driver profile tables are now available, but their partner onboarding APIs are
not implemented yet; those lists remain empty until profiles are added. Orders
and payouts are not included in this portal yet.

## Run the API locally

Install the requirements in a Python virtual environment, start PostgreSQL,
set the environment variables from `.env.example`, apply migrations, then run:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

The FE development server proxies `/api/v1` to `http://127.0.0.1:8000`.
