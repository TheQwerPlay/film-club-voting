import pytest

from tests.helpers import assert_error


def test_create_and_list_members(client, member_factory):
    anya = member_factory(name="Аня")
    boris = member_factory(name="Борис")
    guest = member_factory(name="Гость", is_active=False)

    assert anya["is_active"] is True

    everyone = client.get("/api/members").json()
    assert {m["id"] for m in everyone} == {anya["id"], boris["id"], guest["id"]}

    active = client.get("/api/members", params={"active_only": True}).json()
    assert {m["id"] for m in active} == {anya["id"], boris["id"]}


def test_duplicate_email_conflict(client, member_factory):
    member_factory(email="anya@club.ru")
    resp = client.post("/api/members", json={"name": "Другая Аня", "email": "ANYA@club.ru"})
    assert_error(resp, 409, "member_exists")  # регистр email не должен создавать дубликат


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Я", "email": "ok@club.ru"},  # имя короче 2 символов
        {"name": "Аня", "email": "not-an-email"},  # невалидный email
    ],
)
def test_member_validation(client, payload):
    assert_error(client.post("/api/members", json=payload), 422, "validation_error")
