"""Authentication router: register, login, logout, and profile."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.repositories import audit_repo, user_repo
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    revoke_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer = HTTPBearer(auto_error=False)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_customer(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new CUSTOMER account with Argon2 password hashing."""
    existing = user_repo.get_user_by_email(db, payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = user_repo.create_user(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="CUSTOMER",
    )
    audit_repo.write_audit_log(
        db=db,
        user_id=user.user_id,
        action="USER_REGISTERED",
        entity_type="USER",
        entity_id=str(user.user_id),
    )
    token = create_access_token(str(user.user_id), user.role, user.email)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate a CUSTOMER, AGENT, or ADMIN and return a JWT access token."""
    user = user_repo.get_user_by_email(db, payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )

    token = create_access_token(str(user.user_id), user.role, user.email)
    audit_repo.write_audit_log(
        db=db,
        user_id=user.user_id,
        action="USER_LOGIN",
        entity_type="USER",
        entity_id=str(user.user_id),
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Revoke the current JWT token."""
    if credentials and credentials.credentials:
        revoke_token(credentials.credentials)
    return {"message": f"Logged out {current_user.email} successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's profile."""
    return UserOut.model_validate(current_user)
