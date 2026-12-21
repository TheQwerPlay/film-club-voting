# Film Club Voting API/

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
curl http://127.0.0.1:8000/health
```

### Вариант 3 — запуск для разработки

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload   # http://127.0.0.1:8000/docs
pytest
```
