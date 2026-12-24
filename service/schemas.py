"""Формат запросов и ответов, который FastAPI показывает в /docs."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

DatasetId = Annotated[int, Field(strict=True, gt=0, le=2**32 - 1)]


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: DatasetId = Field(description="Зритель VK-LSVD", examples=[218062])
    item_id: DatasetId = Field(description="Клип VK-LSVD", examples=[5373676])


class Prediction(Pair):
    predicted_watch_time: float = Field(description="Суммарное время просмотра в секундах")
    model_version: str
    cold_start: bool = Field(description="У зрителя нет профиля в таблице признаков")


class HistoryEntry(Prediction):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class Info(BaseModel):
    name: str
    description: str
    model_version: str
    history_last_week: int
    n_users: int
    n_items: int
    example: Pair


class Health(BaseModel):
    status: Literal["ok"]


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class Error(BaseModel):
    detail: str


class InvalidGrant(BaseModel):
    error: Literal["invalid_grant"] = "invalid_grant"
