"""Таблицы PostgreSQL и сессия на один HTTP-запрос."""

from collections.abc import Iterator, Sequence
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import BigInteger, DateTime, ForeignKey, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from service.schemas import Prediction


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    is_active: Mapped[bool] = mapped_column(default=True)


class History(Base):
    __tablename__ = "history"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_id: Mapped[int] = mapped_column(BigInteger)
    item_id: Mapped[int] = mapped_column(BigInteger)
    predicted_watch_time: Mapped[float]
    model_version: Mapped[str]
    cold_start: Mapped[bool]


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


Database = Annotated[Session, Depends(get_session)]


def find_account(session: Session, username: str) -> Account | None:
    return session.scalar(select(Account).where(Account.username == username))


def save_prediction(session: Session, account_id: int, result: Prediction) -> None:
    session.add(History(account_id=account_id, **result.model_dump()))
    session.commit()


def read_history(
    session: Session, account_id: int, user_id: int | None, limit: int, offset: int
) -> Sequence[History]:
    query = select(History).where(History.account_id == account_id)
    if user_id is not None:
        query = query.where(History.user_id == user_id)
    query = query.order_by(History.id.desc()).offset(offset).limit(limit)
    return session.scalars(query).all()
