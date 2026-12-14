"""Выгрузка OpenAPI-схемы из приложения в docs/openapi.json.

Запуск:      python scripts/export_openapi.py
Проверка:    python scripts/export_openapi.py --check   (для CI: не забыли ли обновить доку)
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Скрипт запускают как файл, поэтому sys.path[0] = scripts/ — добавляем корень репозитория
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402

HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def build_schema() -> dict:
    schema = app.openapi()

    if not schema.get("openapi", "").startswith("3."):
        raise SystemExit(f"Неожиданная версия OpenAPI: {schema.get('openapi')}")
    if not schema.get("paths"):
        raise SystemExit("Схема пуста: не подключены роутеры?")

    seen: set[str] = set()
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            if method not in HTTP_METHODS:
                continue
            operation_id = operation.get("operationId")
            if not operation_id:
                raise SystemExit(f"Нет operationId: {method.upper()} {path}")
            if operation_id in seen:
                raise SystemExit(f"Дубликат operationId '{operation_id}' — переименуйте функцию")
            seen.add(operation_id)
    return schema


def render(schema: dict) -> str:
    # sort_keys=True -> стабильный diff между генерациями, CI не шумит лишними изменениями
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Экспорт OpenAPI-схемы")
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "docs" / "openapi.json")
    parser.add_argument("--check", action="store_true", help="только проверить актуальность файла")
    args = parser.parse_args()

    schema = build_schema()
    text = render(schema)
    operations = sum(
        len([m for m in item if m in HTTP_METHODS]) for item in schema["paths"].values()
    )

    if args.check:
        if not args.output.exists():
            print(f"FAIL: {args.output} отсутствует. Запустите экспорт без --check.")
            return 1
        if args.output.read_text(encoding="utf-8") != text:
            print(f"FAIL: {args.output} устарел. Запустите: python scripts/export_openapi.py")
            return 1
        print(f"OK: {args.output} актуален ({len(schema['paths'])} путей, {operations} операций)")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(
        f"OK: {args.output.relative_to(ROOT)} — OpenAPI {schema['openapi']}, "
        f"{len(schema['paths'])} путей, {operations} операций"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())