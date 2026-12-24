"""Аккаунт API и зритель VK-LSVD — разные сущности."""

from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer

from service.db import Account, Database, find_account

password_hasher = PasswordHasher()
bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")


def authenticate(session: Database, username: str, password: str) -> Account | None:
    account = find_account(session, username)
    if not account or not account.is_active:
        return None
    try:
        password_hasher.verify(account.password_hash, password)
    except VerifyMismatchError:
        return None
    return account


def issue_token(account: Account, secret: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)
    return jwt.encode({"sub": str(account.id), "exp": expires}, secret, algorithm="HS256")


def current_account(
    request: Request, session: Database, token: Annotated[str, Depends(bearer)]
) -> Account:
    unauthorized = HTTPException(
        status_code=401,
        detail="Требуется действующий токен",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = jwt.decode(
            token,
            request.app.state.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        account_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized from None

    if not 0 < account_id <= 2**31 - 1:
        raise unauthorized
    account = session.get(Account, account_id)
    if account is None:
        raise unauthorized
    if not account.is_active:
        raise HTTPException(status_code=403, detail="Аккаунт отключён")
    return account


CurrentAccount = Annotated[Account, Depends(current_account)]
