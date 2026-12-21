# Film Club Voting API

[![CI](https://github.com/TheQwerPlay/film-club-voting/actions/workflows/ci.yml/badge.svg)](https://github.com/TheQwerPlay/film-club-voting/actions/workflows/ci.yml)
[![Deploy](https://github.com/TheQwerPlay/film-club-voting/actions/workflows/deploy.yml/badge.svg)](https://github.com/TheQwerPlay/film-club-voting/actions/workflows/deploy.yml)

Лабораторная работа №6 — «Разработка серверного приложения с CI/CD».
Тема **24. Голосование за фильм в киноклубе** (раздел «Клубы и мероприятия»).

Серверное приложение для киноклуба: участники предлагают фильмы на встречу,
голосуют за них, а система подводит итог с учётом кворума и правил ничьей.

| Ресурс | Ссылка |
|---|---|
| Документация API (Swagger UI) | https://theqwerplay.github.io/film-club-voting/ |
| Docker-образ | `ghcr.io/theqwerplay/film-club-voting:latest` |
| Репозиторий | https://github.com/TheQwerPlay/film-club-voting |
| Отчёт | [REPORT.md](REPORT.md) |

## Возможности

**Сценарий A — подготовка встречи.** Организатор создаёт встречу с датой показа
и дедлайном голосования, открывает приём номинаций. Участники предлагают фильмы.

**Сценарий B — голосование и итог.** Каждый участник отдаёт до 3 голосов за разные
фильмы, видит живой рейтинг, может отозвать голос. Организатор закрывает встречу —
система считает голоса, проверяет кворум и определяет победителя.

### Бизнес-правила

| Код | Правило |
|---|---|
| R1 | голосовать можно только во встрече со статусом `open` |
| R2 | голос не принимается после дедлайна |
| R3 | не более **3 голосов** на участника на встречу |
| R4 | за один фильм — не более одного голоса от участника |
| R5 | голосовать и номинировать может только активный участник |
| R6 | отозвать голос можно, пока голосование открыто |
| R7 | дубликат фильма (название без учёта регистра + год) запрещён |
| R8 | номинацию с голосами удалить нельзя |
| R9 | при ничьей побеждает фильм, номинированный **раньше** |
| R10 | кворум — минимум **2 разных проголосовавших**, иначе победителя нет |
| R11 | закрыть можно только открытую встречу, повторно — нельзя |
| R12 | валидация: дедлайн раньше показа, год ∈ [1888, текущий+5], длительность > 0 |
| R13 | номинировать можно только в открытую встречу |
| R14 | номинировать можно только до дедлайна |

Жизненный цикл встречи: `draft → open → closed` (или `cancelled`).

## Стек

Python 3.12 · FastAPI · SQLAlchemy 2.0 · SQLite · Pydantic v2 · Uvicorn ·
pytest + pytest-cov · Ruff · Docker · GitHub Actions · ghcr.io · GitHub Pages · Swagger UI 5

## Быстрый старт

### Вариант 1 — готовый образ из реестра (рекомендуется)

Образ публичный, авторизация не требуется:

```bash
docker run --rm -p 8000:8000 ghcr.io/theqwerplay/film-club-voting:latest
```

- API: http://localhost:8000
- Проверка живости: http://localhost:8000/health
- Документация: https://theqwerplay.github.io/film-club-voting/

С сохранением данных между перезапусками:

```bash
docker run --rm -p 8000:8000 -v filmclub-data:/data ghcr.io/theqwerplay/film-club-voting:latest
```

Без volume данные живут до удаления контейнера.

### Вариант 2 — сборка из исходников

```bash
docker build -t film-club-voting .
docker run --rm -p 8000:8000 -v filmclub-data:/data film-club-voting
```

### Вариант 3 — запуск для разработки

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload      # http://127.0.0.1:8000/docs
```

## API

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/health` | живость сервиса и подключение к БД |
| POST | `/api/members` | зарегистрировать участника |
| GET | `/api/members` | список участников (`?active_only=true`) |
| POST | `/api/meetings` | создать встречу (`draft`) |
| GET | `/api/meetings` | список встреч (`?status=open`) |
| GET | `/api/meetings/{id}` | детали встречи |
| POST | `/api/meetings/{id}/open` | открыть номинации и голосование |
| POST | `/api/meetings/{id}/close` | закрыть и подвести итог |
| POST | `/api/meetings/{id}/cancel` | отменить встречу |
| GET | `/api/meetings/{id}/results` | рейтинг, явка, кворум, победитель |
| POST | `/api/meetings/{id}/nominations` | предложить фильм |
| GET | `/api/meetings/{id}/nominations` | фильмы встречи с числом голосов |
| DELETE | `/api/nominations/{id}` | снять номинацию без голосов |
| POST | `/api/nominations/{id}/votes` | отдать голос |
| DELETE | `/api/nominations/{id}/votes/{member_id}` | отозвать голос |

Всего: 12 путей, 15 операций, OpenAPI 3.1.

### Формат ошибок

Единый конверт для бизнес-правил (409/403/404) и валидации (422):

```json
{
  "error": {
    "code": "vote_limit_exceeded",
    "message": "Лимит голосов на встречу исчерпан (3)"
  }
}
```

`error.code` — машиночитаемый код, на него опирается клиент.

### Пример итога встречи

```json
{
  "meeting_id": 2,
  "status": "closed",
  "total_votes": 3,
  "voters": 3,
  "quorum_required": 2,
  "quorum_reached": true,
  "winner": {
    "nomination_id": 3,
    "title": "Бегущий по лезвию",
    "year": 1982,
    "votes": 3,
    "position": 1
  },
  "standings": []
}
```

У открытой встречи `winner` всегда `null` — лидер виден по порядку `standings`.

## Тесты и проверки

```bash
pytest                                        # 42 сценария
pytest -vv --cov=app --cov-report=term-missing # с покрытием
ruff check .                                   # стиль и потенциальные ошибки
python scripts/export_openapi.py --check       # актуальность docs/openapi.json
```

Тесты используют изолированную in-memory SQLite на каждый сценарий,
внешние сервисы и Docker не требуются.

## CI/CD

| Событие | Workflow | Что делает |
|---|---|---|
| Pull Request | `ci.yml` | Ruff, pytest с покрытием, проверка актуальности OpenAPI |
| push в `main` | `deploy.yml` | публикация образа в ghcr.io (`latest`, `main`, `sha-<commit>`) и документации на GitHub Pages |

Документация генерируется из кода (`app.openapi()`), поэтому не может разойтись с реализацией.

## Структура проекта

```
app/
  main.py            # приложение, CORS, обработчики ошибок
  config.py          # настройки (env-переменные)
  database.py        # engine, сессии, PRAGMA foreign_keys
  models.py          # SQLAlchemy-модели
  schemas.py         # Pydantic-схемы и валидация
  routers/           # HTTP-слой
  services/          # бизнес-правила R1–R14
tests/               # 42 сценария, изолированная БД
docs/                # index.html (Swagger UI) + openapi.json → GitHub Pages
scripts/             # export_openapi.py, seed.py
.github/workflows/   # ci.yml, deploy.yml
Dockerfile
```

## Настройки

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `CLUB_DATABASE_URL` | `sqlite:///./data/club.db` (в образе `sqlite:////data/club.db`) | путь к БД |
| `CLUB_MAX_VOTES_PER_MEETING` | `3` | лимит голосов (R3) |
| `CLUB_MIN_QUORUM` | `2` | кворум (R10) |
| `CLUB_CORS_ORIGINS` | `["*"]` | разрешённые источники, JSON-массив |

Тесты рассчитаны на значения по умолчанию.

## Примечания

- Все даты хранятся в UTC без часового пояса; входные значения с таймзоной нормализуются.
- CORS открыт: фронтенд с GitHub Pages может обращаться к локально запущенному серверу.
- Аутентификация сознательно не реализована: участник выбирается из списка,
  его `id` передаётся в запросах. Это упрощает демонстрацию клиентского приложения.
