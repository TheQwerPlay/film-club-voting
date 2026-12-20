# Film Club Voting API

Лабораторная работа №6: серверное приложение с CI/CD.
Тема 24 — «Голосование за фильм в киноклубе».

Стек: Python 3.12, FastAPI, SQLAlchemy 2.0, SQLite, pytest, Docker, GitHub Actions.

## Документация API

https://theqwerplay.github.io/film-club-voting/

Образ публикуется в GitHub Container Registry при каждом изменении ветки `main`
и доступен для скачивания **без авторизации**.

    ghcr.io/theqwerplay/film-club-voting:latest

Запуск:

```bash
docker run --rm -p 8000:8000 ghcr.io/theqwerplay/film-club-voting:latest