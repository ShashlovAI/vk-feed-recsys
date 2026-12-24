<div align="center">

# Beyond Watch Time

**Многоцелевое ранжирование коротких видео ВКонтакте**

Годовой проект · Магистратура «Искусственный интеллект» · ФКН НИУ ВШЭ · 2026/27 · трек ML

[Анализ данных](notebooks/eda.ipynb) · [Модели](notebooks/baseline.ipynb) · [Запуск сервиса](service/README.md) · [План работы](#план-работы)

</div>

---

В [выборке VK-LSVD за недели 0–24](notebooks/eda.ipynb) среднее время просмотра клипа с дизлайком составило **26,62 с**, без дизлайка — **17,33 с**. А в 45,08% пар «зритель — клип» с лайком суммарное время просмотра оказалось меньше длины ролика.

Цель проекта — собрать персональную ленту из 20 клипов. Базовая модель ранжирует видео по прогнозу времени просмотра. На отложенной неделе предстоит проверить, как изменится лента, если учесть ещё и лайки, дизлайки и разнообразие авторов.

## Прогноз времени просмотра

На валидационной неделе 25 обе регрессии снизили RMSE с **26,07 до 23,75 с** по сравнению с константой.

| Модель | RMSE, с ↓ | NDCG@10 ↑ |
|:---|---:|---:|
| Константа | 26,07 | 0,3884 |
| Линейная регрессия | 23,75 | 0,5348 |
| Ridge | 23,75 | 0,5348 |

В [расчёт RMSE](notebooks/baseline.ipynb) вошла 1 516 831 пара «зритель — клип». NDCG@10 рассчитана для 26 872 зрителей с 20 и более клипами за неделю. Для каждого зрителя ранжировались только клипы, с которыми он уже взаимодействовал.

[Сервис на FastAPI](service/README.md) возвращает прогноз Ridge для одной пары `user_id` и `item_id`. Поиск кандидатов для ленты пока не реализован.

## Данные

[VK-LSVD](https://huggingface.co/datasets/deepvk/VK-LSVD) · Apache 2.0 · [Статья авторов](https://arxiv.org/abs/2602.04567) · [Срез `up0.01_ir0.01`](https://huggingface.co/datasets/deepvk/VK-LSVD/tree/main/subsamples/up0.01_ir0.01)

В выборке за недели 0–24 собраны 35 612 447 пар «зритель — клип». В неё вошли 100 000 самых активных зрителей и 165 821 клип. Неделя 25 отведена для валидации, неделя 26 — для финального теста.

## Команда и куратор

**Студент** — [Алексей Шашлов](https://t.me/shashlov_ai) · **Куратор** — [Роман Хамрин](https://t.me/roman_khamrin)

## План работы

<details>
<summary>Этапы проекта и сроки</summary>

| № | Чекпойнт | Дедлайн | Что делаем | Статус |
|---|---|---|---|---|
| 1 | **Старт и планирование** | 06.10.2026 | Тема, куратор, план; репозиторий и README | ✅ |
| 2 | **EDA** | 07.11.2026 | Проверили качество данных и связь времени просмотра с длительностью клипов и реакциями на 35 612 447 парах за недели 0–24. [Ноутбук EDA](notebooks/eda.ipynb) | ✅ |
| 3 | **Первые ML-модели** | 10.12.2026 | На неделе 25 сравнили константу, линейную регрессию и Ridge для прогноза времени просмотра. У обеих регрессий RMSE — 23,75 с против 26,07 с у константы, NDCG@10 — 0,5348 против 0,3884 среди зрителей с ≥20 клипами. [Ноутбук с моделями](notebooks/baseline.ipynb) | ✅ |
| 4 | **ML-сервис** | 24.12.2026 | FastAPI возвращает прогноз времени просмотра по модели Ridge и сохраняет историю в PostgreSQL. На пяти контрольных парах прогнозы API совпали с прогнозами ноутбука. [PR №1](https://github.com/ShashlovAI/vk-feed-recsys/pull/1) | ✅ |
| — | **Промежуточная защита** | 10–15.01.2027 | | ⬜ |
| 5 | **Улучшение модели** | 15.03.2027 | | ⬜ |
| 6 | **Нейронные сети** | 05.05.2027 | | ⬜ |
| 7 | **Финальные доработки** | до защиты | | ⬜ |
| — | **Итоговая защита** | 13–20.06.2027 | | ⬜ |

</details>

## Воспроизведение

<details>
<summary>Запуск API в Docker, пример запроса и тесты</summary>

[Модель и таблицы признаков](demo/README.md) уже в репозитории. Для запуска нужны Docker с Compose и свободный порт 8000. Примеры используют Bash или Zsh, Python 3 и curl. [Руководство по API](service/README.md) описывает маршруты, расчёт прогноза и проверку истории.

В корне проекта один раз создайте `.env` с независимыми секретами. Команда не перезапишет существующий файл. Описание переменных есть в [`.env.example`](.env.example).

```bash
python3 - <<'PY'
from pathlib import Path
import secrets
import os

os.umask(0o077)
with Path(".env").open("x") as f:
    f.write("API_USERNAME=student\n")
    for name in ("API_PASSWORD", "JWT_SECRET", "POSTGRES_PASSWORD"):
        f.write(f"{name}={secrets.token_hex(32)}\n")
PY
```

Запустите API и PostgreSQL. При первом запуске контейнер API применит миграции Alembic и создаст аккаунт.

```bash
docker compose up -d --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8000/health
```

Ожидаемый ответ — `{"status":"ok"}`. В [Swagger UI](http://127.0.0.1:8000/docs) нажмите **Authorize** и введите логин и пароль из `.env`.

Для прогноза через curl получите токен и передайте его в `POST /forward`.

```bash
BASE=http://127.0.0.1:8000
curl -fsS "$BASE/info"

get_token() {
  curl -fsS "$BASE/auth/token" \
    --data-urlencode "username=$(grep '^API_USERNAME=' .env | cut -d= -f2-)" \
    --data-urlencode "password=$(grep '^API_PASSWORD=' .env | cut -d= -f2-)" |
    python3 -c 'import sys, json; print(json.load(sys.stdin)["access_token"])'
}
TOKEN=$(get_token)
PAIR='{"user_id":218062,"item_id":5373676}'

curl -fsS "$BASE/forward" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d "$PAIR"
```

Сервис вернёт HTTP 200. Последние знаки прогноза могут отличаться.

```json
{
  "user_id": 218062,
  "item_id": 5373676,
  "predicted_watch_time": 30.729170552078752,
  "model_version": "ridge-v1",
  "cold_start": false
}
```

Миграции и загрузку начального аккаунта можно повторить вручную на работающем сервисе.

```bash
docker compose exec -T api alembic upgrade head
docker compose exec -T api python -m service.seed
```

Для запуска [тестов](tests/test_api.py) нужен [uv](https://docs.astral.sh/uv/). Тесты используют отдельную временную БД.

```bash
uv run --locked --no-dev --group test python -m pytest -q
```

</details>

<details>
<summary>Ноутбуки, исходные данные и экспорт модели</summary>

Для повторения расчётов нужны Python 3.12 и [uv](https://docs.astral.sh/uv/). Запустите Jupyter из корня репозитория.

```bash
uv sync --locked
uv run jupyter lab
```

Для просмотра сохранённых результатов исходные данные не нужны. Для повторного выполнения анализа скачайте из [VK-LSVD на Hugging Face](https://huggingface.co/datasets/deepvk/VK-LSVD/tree/main) все 25 файлов `week_00.parquet`–`week_24.parquet` среза `up0.01_ir0.01` и два файла метаданных. Для запуска `baseline.ipynb` и `baseline_export.ipynb` дополнительно скачайте `week_25.parquet` из [папки validation того же среза](https://huggingface.co/datasets/deepvk/VK-LSVD/tree/main/subsamples/up0.01_ir0.01/validation). Ноутбуки читают файлы из каталога проекта.

```text
data/raw/
├── subsamples/up0.01_ir0.01/
│   ├── train/
│   │   ├── week_00.parquet
│   │   ├── …
│   │   └── week_24.parquet
│   └── validation/
│       └── week_25.parquet
└── metadata/
    ├── users_metadata.parquet
    └── items_metadata.parquet
```

Исходные логи и метаданные исключены из Git. Скачивать эмбеддинги клипов не требуется.

[Ноутбук экспорта](notebooks/baseline_export.ipynb) создаёт модель и таблицы признаков для сервиса. [Параметры обучения и проверка прогноза](service/README.md#экспорт-модели)

</details>
