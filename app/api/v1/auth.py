from datetime import timedelta
from uuid import uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.rate_limit import limiter
from app.core.config import (
    APP_ENV,
    AUTH_TEST_OTP_ENABLED,
    AUTH_TEST_OTP_TTL_SECONDS,
    JWT_ACCESS_TOKEN_MINUTES,
    JWT_REFRESH_TOKEN_DAYS,
)
from app.core.dependencies import get_current_user
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    create_otp_hash,
    create_refresh_token,
    decode_token,
    hash_password,
    issue_refresh_session,
    utc_now,
    verify_otp,
    verify_password,
)
from app.database.session import get_db
from app.models.auth import AuthChallenge, RefreshSession
from app.models.enums import RoleName, UserStatus
from app.models.identity import CustomerProfile, Role, User
from app.schemas.auth import (
    AuthTokenResponse,
    AuthenticatedUser,
    LoginOtpRequest,
    OtpChallengeResponse,
    RegisterOtpRequest,
    VerifyOtpRequest,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
OTP_MAX_ATTEMPTS = 5
REFRESH_COOKIE_NAME = "fudy_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def _require_test_otp() -> None:
    if not AUTH_TEST_OTP_ENABLED or APP_ENV not in {"development", "test"}:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Xác thực OTP chưa được cấu hình. Hãy tích hợp nhà cung cấp OTP thật.",
        )


def _challenge_response(challenge: AuthChallenge) -> OtpChallengeResponse:
    remaining = max(0, int((challenge.expires_at - utc_now()).total_seconds()))
    return OtpChallengeResponse(
        challenge_id=challenge.id,
        expires_in=remaining,
        message="Mã xác thực đã được gửi nếu tài khoản đáp ứng điều kiện.",
    )


def _create_challenge(
    db: Session,
    *,
    phone: str,
    purpose: str,
    full_name: str | None = None,
    password_hash: str | None = None,
    user_id=None,
) -> AuthChallenge:
    now = utc_now()
    previous = db.scalars(
        select(AuthChallenge)
        .where(
            AuthChallenge.phone == phone,
            AuthChallenge.purpose == purpose,
            AuthChallenge.consumed_at.is_(None),
        )
        .with_for_update()
    )
    for old_challenge in previous:
        old_challenge.consumed_at = now

    challenge_id = uuid4()
    challenge = AuthChallenge(
        id=challenge_id,
        phone=phone,
        purpose=purpose,
        code_hash=create_otp_hash(challenge_id),
        full_name=full_name,
        password_hash=password_hash,
        user_id=user_id,
        expires_at=now + timedelta(seconds=AUTH_TEST_OTP_TTL_SECONDS),
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge


def _authenticated_user(user: User) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        roles=[role.name.value for role in user.roles],
    )


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=APP_ENV == "production",
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
        max_age=JWT_REFRESH_TOKEN_DAYS * 24 * 60 * 60,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=APP_ENV == "production",
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def _token_response(db: Session, user: User, response: Response) -> AuthTokenResponse:
    refresh_token, _ = issue_refresh_session(db, user)
    access_token = create_access_token(user)
    db.commit()
    _set_refresh_cookie(response, refresh_token)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=JWT_ACCESS_TOKEN_MINUTES * 60,
        user=_authenticated_user(user),
    )


@router.post("/register/request-otp", response_model=OtpChallengeResponse, status_code=202)
@limiter.limit("5/minute")
def request_registration_otp(
    payload: RegisterOtpRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OtpChallengeResponse:
    _ = request
    _require_test_otp()
    existing_user = db.scalar(select(User.id).where(User.phone == payload.phone))
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="Số điện thoại đã được đăng ký.")

    challenge = _create_challenge(
        db,
        phone=payload.phone,
        purpose="register",
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    return _challenge_response(challenge)


@router.post("/login/request-otp", response_model=OtpChallengeResponse, status_code=202)
@limiter.limit("5/minute")
def request_login_otp(
    payload: LoginOtpRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OtpChallengeResponse:
    _ = request
    _require_test_otp()
    user = db.scalar(
        select(User).options(selectinload(User.roles)).where(User.phone == payload.phone)
    )
    password_valid = verify_password(
        payload.password,
        user.password_hash if user is not None else DUMMY_PASSWORD_HASH,
    )
    if user is None or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Số điện thoại hoặc mật khẩu không chính xác.",
        )
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản hiện không hoạt động.")

    challenge = _create_challenge(
        db,
        phone=user.phone,
        purpose="login",
        user_id=user.id,
    )
    return _challenge_response(challenge)


@router.post("/admin/request-otp", response_model=OtpChallengeResponse, status_code=202)
@limiter.limit("5/minute")
def request_admin_login_otp(
    payload: LoginOtpRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OtpChallengeResponse:
    _ = request
    _require_test_otp()
    user = db.scalar(
        select(User).options(selectinload(User.roles)).where(User.phone == payload.phone)
    )
    password_valid = verify_password(
        payload.password,
        user.password_hash if user is not None else DUMMY_PASSWORD_HASH,
    )
    is_admin = user is not None and any(role.name == RoleName.ADMIN for role in user.roles)
    if not user or not password_valid or not is_admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thông tin đăng nhập quản trị không chính xác.",
        )
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản hiện không hoạt động.")

    challenge = _create_challenge(
        db,
        phone=user.phone,
        purpose="admin_login",
        user_id=user.id,
    )
    return _challenge_response(challenge)


@router.post("/verify-otp", response_model=AuthTokenResponse)
@limiter.limit("10/minute")
def verify_auth_otp(
    payload: VerifyOtpRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    _ = request
    _require_test_otp()
    challenge = db.scalar(
        select(AuthChallenge)
        .where(AuthChallenge.id == payload.challenge_id)
        .with_for_update()
    )
    now = utc_now()
    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(status_code=400, detail="Yêu cầu xác thực không hợp lệ hoặc đã được sử dụng.")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="Mã xác thực đã hết hạn. Vui lòng thử lại.")
    if challenge.failed_attempts >= OTP_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Đã vượt quá số lần nhập OTP cho phép.")
    if not verify_otp(challenge.id, payload.otp, challenge.code_hash):
        challenge.failed_attempts += 1
        attempts_exhausted = challenge.failed_attempts >= OTP_MAX_ATTEMPTS
        if attempts_exhausted:
            challenge.consumed_at = now
        db.commit()
        if attempts_exhausted:
            raise HTTPException(status_code=429, detail="Đã vượt quá số lần nhập OTP cho phép.")
        raise HTTPException(status_code=400, detail="Mã OTP không chính xác.")

    if challenge.purpose == "register":
        if not challenge.full_name or not challenge.password_hash:
            raise HTTPException(status_code=400, detail="Thông tin đăng ký không đầy đủ.")
        if db.scalar(select(User.id).where(User.phone == challenge.phone)) is not None:
            challenge.consumed_at = now
            db.commit()
            raise HTTPException(status_code=409, detail="Số điện thoại đã được đăng ký.")

        user = User(
            full_name=challenge.full_name,
            phone=challenge.phone,
            password_hash=challenge.password_hash,
            status=UserStatus.ACTIVE,
        )
        db.add(user)
        db.flush()
        customer_role = db.scalar(select(Role).where(Role.name == RoleName.CUSTOMER))
        if customer_role is None:
            customer_role = Role(name=RoleName.CUSTOMER)
            db.add(customer_role)
            db.flush()
        user.roles.append(customer_role)
        db.add(CustomerProfile(user_id=user.id))
    elif challenge.purpose in {"login", "admin_login"}:
        user = db.scalar(
            select(User).options(selectinload(User.roles)).where(User.id == challenge.user_id)
        )
        if user is None or user.status != UserStatus.ACTIVE:
            challenge.consumed_at = now
            db.commit()
            raise HTTPException(status_code=403, detail="Tài khoản hiện không hoạt động.")
        if challenge.purpose == "admin_login" and not any(
            role.name == RoleName.ADMIN for role in user.roles
        ):
            challenge.consumed_at = now
            db.commit()
            raise HTTPException(status_code=403, detail="Tài khoản không còn quyền quản trị.")
    else:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="Loại yêu cầu xác thực không hợp lệ.")

    challenge.consumed_at = now
    try:
        return _token_response(db, user, response)
    except IntegrityError as error:
        db.rollback()
        original_error = getattr(error.orig, "sqlstate", None)
        constraint_name = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if original_error == "23505" and constraint_name == "ix_users_phone":
            raise HTTPException(status_code=409, detail="Số điện thoại đã được đăng ký.") from None
        raise


@router.post("/refresh", response_model=None)
def refresh_access_token(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthTokenResponse | JSONResponse:
    token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not token:
        return _refresh_unauthorized("Phiên đăng nhập đã hết hạn.")
    try:
        claims = decode_token(token, "refresh")
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return _refresh_unauthorized("Phiên đăng nhập đã hết hạn.")

    session = db.scalar(
        select(RefreshSession).where(RefreshSession.jti == claims["jti"]).with_for_update()
    )
    now = utc_now()
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
        or str(session.user_id) != claims["sub"]
    ):
        return _refresh_unauthorized("Phiên đăng nhập đã hết hạn.")

    user = db.scalar(
        select(User).options(selectinload(User.roles)).where(User.id == session.user_id)
    )
    if user is None or user.status != UserStatus.ACTIVE:
        session.revoked_at = now
        db.commit()
        return _refresh_unauthorized("Tài khoản hiện không hoạt động.")

    session.revoked_at = now
    refresh_token, _ = issue_refresh_session(db, user)
    access_token = create_access_token(user)
    db.commit()
    _set_refresh_cookie(response, refresh_token)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=JWT_ACCESS_TOKEN_MINUTES * 60,
        user=_authenticated_user(user),
    )


def _refresh_unauthorized(detail: str) -> JSONResponse:
    response = JSONResponse(status_code=401, content={"detail": detail})
    _clear_refresh_cookie(response)
    return response


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    token = request.cookies.get(REFRESH_COOKIE_NAME)
    if token:
        try:
            claims = decode_token(token, "refresh")
        except (jwt.InvalidTokenError, KeyError, ValueError):
            claims = None
        if claims is not None:
            session = db.get(RefreshSession, claims["jti"])
            if session is not None and session.revoked_at is None:
                session.revoked_at = utc_now()
                db.commit()
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=AuthenticatedUser)
def get_me(user: User = Depends(get_current_user)) -> AuthenticatedUser:
    return _authenticated_user(user)
