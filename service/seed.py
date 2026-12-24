"""Первый запуск после alembic upgrade head. Повторный запуск сохраняет аккаунт."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from service.auth import password_hasher
from service.db import Account, find_account


def seed() -> None:
    username = os.environ["API_USERNAME"]
    password = os.environ["API_PASSWORD"]
    if not username.strip() or not password:
        raise ValueError("Укажите API_USERNAME и API_PASSWORD")

    engine = create_engine(os.environ["DATABASE_URL"])
    with Session(engine) as session:
        if find_account(session, username) is None:
            session.add(Account(username=username, password_hash=password_hasher.hash(password)))
            session.commit()
    engine.dispose()


if __name__ == "__main__":
    seed()
