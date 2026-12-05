import os


APP_NAME = os.getenv("APP_NAME", "FastAPI Backend")
DEBUG = os.getenv("DEBUG", "false").strip().lower() in {"1", "true", "yes", "on"}
APP_ENV = os.getenv("APP_ENV", "production").strip().lower()
AUTH_TEST_OTP_ENABLED = os.getenv("AUTH_TEST_OTP_ENABLED", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
TEST_OTP_CODE = os.getenv("TEST_OTP_CODE", "3636")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ACCESS_TOKEN_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "15"))
JWT_REFRESH_TOKEN_DAYS = int(os.getenv("JWT_REFRESH_TOKEN_DAYS", "7"))
JWT_ISSUER = os.getenv("JWT_ISSUER", "fudy-api")
AUTH_TEST_OTP_TTL_SECONDS = int(os.getenv("AUTH_TEST_OTP_TTL_SECONDS", "300"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]


def validate_auth_settings() -> None:
    if APP_ENV not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV must be development, test, or production.")
    if len(JWT_SECRET_KEY) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters.")
    if APP_ENV == "production" and AUTH_TEST_OTP_ENABLED:
        raise RuntimeError("AUTH_TEST_OTP_ENABLED must be false in production.")
    if APP_ENV == "production" and "dev-only" in JWT_SECRET_KEY.lower():
        raise RuntimeError("Replace the development JWT secret before production.")
    if AUTH_TEST_OTP_ENABLED and APP_ENV not in {"development", "test"}:
        raise RuntimeError("The fixed OTP can only be enabled in development or test.")
    if not 4 <= len(TEST_OTP_CODE) <= 8 or not TEST_OTP_CODE.isdigit():
        raise RuntimeError("TEST_OTP_CODE must contain 4 to 8 digits.")
    if JWT_ACCESS_TOKEN_MINUTES <= 0 or JWT_REFRESH_TOKEN_DAYS <= 0:
        raise RuntimeError("JWT token lifetimes must be positive.")
    if AUTH_TEST_OTP_TTL_SECONDS <= 0:
        raise RuntimeError("AUTH_TEST_OTP_TTL_SECONDS must be positive.")
