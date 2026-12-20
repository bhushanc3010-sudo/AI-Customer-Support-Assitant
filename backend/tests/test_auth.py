"""Authentication, Argon2 hashing, JWT validation, and RBAC tests."""

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.routers.auth import login, register_customer
from app.schemas.auth import LoginRequest, RegisterRequest
from app.security import (
    create_access_token,
    decode_access_token,
    get_current_user,
    require_roles,
    revoke_token,
)


def test_register_login_and_jwt_validation(db_session):
    res = register_customer(
        RegisterRequest(full_name="Test User", email="test@example.com", password="Password123!"),
        db=db_session,
    )
    assert res.user.email == "test@example.com"
    assert res.user.role == "CUSTOMER"

    login_res = login(LoginRequest(email="test@example.com", password="Password123!"), db=db_session)
    payload = decode_access_token(login_res.access_token)
    assert payload["role"] == "CUSTOMER"

    user = get_current_user(
        HTTPAuthorizationCredentials(scheme="Bearer", credentials=login_res.access_token),
        db=db_session,
    )
    assert user.email == "test@example.com"


def test_invalid_credentials_rejected(db_session, seeded_users):
    with pytest.raises(HTTPException) as exc:
        login(LoginRequest(email="alice@example.com", password="WrongPassword"), db=db_session)
    assert exc.value.status_code == 401


def test_logout_revokes_token(db_session, seeded_users):
    customer = seeded_users["customer"]
    token = create_access_token(str(customer.user_id), customer.role, customer.email)
    revoke_token(token)
    with pytest.raises(HTTPException) as exc:
        decode_access_token(token)
    assert exc.value.status_code == 401


def test_rbac_blocks_customer_from_admin_role(seeded_users):
    checker = require_roles("ADMIN")
    with pytest.raises(HTTPException) as exc:
        checker(current_user=seeded_users["customer"])
    assert exc.value.status_code == 403
