"""Общие проверки для тестов API."""


def assert_error(response, status_code: int, code: str) -> None:
    """Проверяем и HTTP-статус, и машиночитаемый код ошибки из конверта {"error": {...}}."""
    assert response.status_code == status_code, response.text
    assert response.json()["error"]["code"] == code
