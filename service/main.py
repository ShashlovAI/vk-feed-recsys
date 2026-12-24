"""Запуск приложения и пять HTTP-маршрутов."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError

from service.auth import CurrentAccount, authenticate, issue_token
from service.db import Account, Database, History, read_history, save_prediction
from service.schemas import Error, Health, HistoryEntry, Info, InvalidGrant, Pair, Prediction, Token
from src.predict import Predictor, UnknownClip

DEMO = Path(__file__).resolve().parents[1] / "demo"


@asynccontextmanager
async def lifespan(app: FastAPI):
    secret = os.environ["JWT_SECRET"]
    if len(secret.encode()) < 32:
        raise ValueError("Для JWT_SECRET требуется не менее 32 байт")
    app.state.jwt_secret = secret
    app.state.predictor = Predictor(DEMO)
    app.state.engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
    try:
        yield
    finally:
        app.state.engine.dispose()


app = FastAPI(
    title="Beyond Watch Time",
    description="Прогноз времени просмотра одного клипа. Для входа нажмите Authorize.",
    lifespan=lifespan,
)
auth_errors = {
    401: {"model": Error, "description": "Нет действующего JWT"},
    403: {"model": Error, "description": "Аккаунт отключён"},
}


@app.get("/info", summary="Описание модели и пример входных данных")
def info(request: Request) -> Info:
    model = request.app.state.predictor
    return Info(
        name=app.title,
        description="Ridge прогнозирует суммарное время просмотра клипа в секундах.",
        model_version=model.version,
        history_last_week=model.history_last_week,
        n_users=len(model.viewers),
        n_items=len(model.clips),
        example=Pair(user_id=218062, item_id=5373676),
    )


@app.get("/health", summary="Готовность сервиса", responses={503: {"model": Error}})
def health(session: Database) -> Health:
    """Модель и таблицы признаков загружаются до приёма запросов. Здесь проверяем БД."""
    try:
        account_id = session.scalar(select(Account.id).limit(1))
        session.scalar(select(History.id).limit(1))
    except SQLAlchemyError:
        raise HTTPException(503, "База данных недоступна") from None
    if account_id is None:
        raise HTTPException(503, "Начальный аккаунт ещё не создан")
    return Health(status="ok")


@app.post("/auth/token", summary="Получить JWT на 30 минут", responses={400: {"model": InvalidGrant}})
def login(
    request: Request, form: Annotated[OAuth2PasswordRequestForm, Depends()], session: Database
) -> Token:
    """Передайте username и password как поля формы OAuth2."""
    account = authenticate(session, form.username, form.password)
    if account is None:
        return JSONResponse(status_code=400, content=InvalidGrant().model_dump())
    return Token(access_token=issue_token(account, request.app.state.jwt_secret))


@app.post(
    "/forward",
    summary="Рассчитать прогноз и сохранить его в истории",
    responses={**auth_errors, 404: {"model": Error, "description": "Неизвестный клип"}},
)
def forward(pair: Pair, request: Request, session: Database, account: CurrentAccount) -> Prediction:
    """Если зрителя нет в таблице, используем среднее по всем зрителям и нулевую поправку."""
    model = request.app.state.predictor
    try:
        seconds, cold_start = model.predict(pair.user_id, pair.item_id)
    except UnknownClip:
        raise HTTPException(404, "Клип отсутствует в каталоге") from None

    result = Prediction(
        user_id=pair.user_id,
        item_id=pair.item_id,
        predicted_watch_time=seconds,
        model_version=model.version,
        cold_start=cold_start,
    )
    save_prediction(session, account.id, result)
    return result


@app.get("/history", summary="История прогнозов текущего аккаунта", responses=auth_errors)
def history(
    session: Database,
    account: CurrentAccount,
    user_id: Annotated[int | None, Query(gt=0, le=2**32 - 1, description="Зритель VK-LSVD")] = None,
    limit: Annotated[int, Query(gt=0, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> list[HistoryEntry]:
    """Сначала отбор по аккаунту и зрителю, затем сортировка по убыванию ID и страница."""
    records = read_history(session, account.id, user_id, limit, offset)
    return [HistoryEntry.model_validate(record) for record in records]
