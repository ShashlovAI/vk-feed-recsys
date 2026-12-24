import json
import secrets
from pathlib import Path

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from service.db import Account
from service.main import app
from service.seed import seed

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = json.loads((ROOT / "tests/reference.json").read_text(encoding="utf-8"))
PAIR = {"user_id": 218062, "item_id": 5373676}


@pytest.fixture
def credentials(tmp_path, monkeypatch):
    # Каждый тест получает собственный файл SQLite и случайные ключи.
    login = {"username": "test", "password": secrets.token_hex(16)}
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.sqlite'}")
    monkeypatch.setenv("API_USERNAME", login["username"])
    monkeypatch.setenv("API_PASSWORD", login["password"])
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    seed()
    return login


@pytest.fixture
def client(credentials):
    with TestClient(app) as api:
        yield api


def login_headers(api, credentials):
    response = api.post("/auth/token", data=credentials)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def headers(client, credentials):
    return login_headers(client, credentials)


def test_info_and_docs(client):
    response = client.get("/info")
    assert response.status_code == 200
    info = response.json()
    assert info["name"] == "Beyond Watch Time"
    assert "Ridge" in info["description"]
    assert info["example"] == PAIR
    assert info["model_version"] == "ridge-v1"
    assert info["history_last_week"] == 24
    assert (info["n_users"], info["n_items"]) == (100_000, 169_965)
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    route = client.get("/openapi.json").json()["paths"]["/forward"]["post"]
    assert route["security"]
    assert "application/json" in route["requestBody"]["content"]


def test_notebook_parity(client, headers):
    assert len(EXAMPLES) == 5
    for example in EXAMPLES:
        pair = {"user_id": example["user_id"], "item_id": example["item_id"]}
        row, cold_start = app.state.predictor.features(**pair)
        assert not cold_start
        assert list(row.columns) == list(app.state.predictor.model.feature_names_in_)
        for name in row.columns:
            assert row.at[0, name] == pytest.approx(example[name], rel=0, abs=1e-10)
        response = client.post("/forward", json=pair, headers=headers)
        assert response.status_code == 200
        assert response.json() == {
            **pair,
            "predicted_watch_time": pytest.approx(example["predicted_watch_time"], rel=0, abs=1e-6),
            "model_version": "ridge-v1",
            "cold_start": False,
        }


def test_new_viewer_and_missing_clip(client, headers):
    new_viewer = {**PAIR, "user_id": 999_999_999}
    row, cold_start = app.state.predictor.features(**new_viewer)
    assert cold_start
    assert row.at[0, "viewer_mean"] == pytest.approx(17.332869010657987)
    assert row.at[0, "viewer_duration_deviation"] == 0
    response = client.post("/forward", headers=headers, json=new_viewer)
    assert response.status_code == 200
    assert response.json()["cold_start"] is True
    for pair in [PAIR, new_viewer]:
        missing = {**pair, "item_id": 999_999_999}
        assert client.post("/forward", headers=headers, json=missing).status_code == 404
    assert len(client.get("/history", headers=headers).json()) == 1


def test_bad_input(client, headers):
    for body in [{"user_id": 1}, {**PAIR, "item_id": -1}, {**PAIR, "user_id": "123"}]:
        assert client.post("/forward", json=body, headers=headers).status_code == 422
    for query in ["limit=0", "limit=-1", "offset=-1"]:
        assert client.get("/history?" + query, headers=headers).status_code == 422
    assert client.get("/history", headers=headers).json() == []


def test_protected_write_and_restart(credentials):
    with TestClient(app) as api:
        bad_login = api.post("/auth/token", data={**credentials, "password": "wrong"})
        assert bad_login.status_code == 400
        headers = login_headers(api, credentials)
        token = headers["Authorization"].split()[1]
        secret = app.state.jwt_secret
        claims = jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["sub", "exp"]})
        assert claims["sub"] == "1"
        forged = jwt.encode(claims, secrets.token_hex(32), algorithm="HS256")
        expired = jwt.encode({**claims, "exp": 1}, secret, algorithm="HS256")
        assert api.get("/history", headers=headers).json() == []
        for bad in [None, "invalid", forged, expired]:
            invalid = {"Authorization": f"Bearer {bad}"} if bad else {}
            assert api.post("/forward", json=PAIR, headers=invalid).status_code == 401
            assert api.get("/history", headers=invalid).status_code == 401
            assert api.get("/history", headers=headers).json() == []

        result = api.post("/forward", json=PAIR, headers=headers)
        assert result.status_code == 200
        saved = api.get("/history", headers=headers).json()
        assert len(saved) == 1
        assert saved[0] == {**result.json(), "id": 1, "created_at": saved[0]["created_at"]}

    seed()
    with TestClient(app) as restarted:
        headers = login_headers(restarted, credentials)
        assert restarted.get("/history", headers=headers).json() == saved


def test_inactive_account(client, headers):
    with Session(app.state.engine) as session:
        account = session.scalar(select(Account))
        account.is_active = False
        session.commit()
    assert client.post("/forward", headers=headers, json=PAIR).status_code == 403


def test_history_pages(client, headers):
    for viewer in [218062, 218062, 16845, 218062, 218062]:
        pair = {**PAIR, "user_id": viewer}
        assert client.post("/forward", json=pair, headers=headers).status_code == 200
    path = "/history?user_id=218062&limit=2"
    first = client.get(path + "&offset=0", headers=headers).json()
    second = client.get(path + "&offset=2", headers=headers).json()
    assert [row["id"] for row in first] == [5, 4]
    assert [row["id"] for row in second] == [2, 1]
    assert all(row["user_id"] == 218062 for row in first + second)
    assert client.get(path + "&offset=4", headers=headers).json() == []
    assert client.get("/history?user_id=1", headers=headers).json() == []
