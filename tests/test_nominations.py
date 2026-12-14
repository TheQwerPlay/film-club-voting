import pytest
from sqlalchemy import func, select

from app.models import Nomination, Vote
from tests.helpers import assert_error


def test_create_and_list_with_counts(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    arrival = nomination_factory(meeting["id"], member["id"], title="Прибытие", year=2016)
    nomination_factory(meeting["id"], member["id"], title="Дюна", year=2021)

    client.post(f"/api/nominations/{arrival['id']}/votes", json={"member_id": member["id"]})

    items = client.get(f"/api/meetings/{meeting['id']}/nominations").json()
    assert [(i["title"], i["votes_count"]) for i in items] == [("Прибытие", 1), ("Дюна", 0)]


def test_duplicate_title_ignores_case_and_spaces(
    client, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nomination_factory(meeting["id"], member["id"], title="Прибытие", year=2016)

    resp = client.post(
        f"/api/meetings/{meeting['id']}/nominations",
        json={"title": "  прибытие  ", "year": 2016, "proposed_by": member["id"]},
    )
    assert_error(resp, 409, "nomination_duplicate")  # R7

    other_year = client.post(
        f"/api/meetings/{meeting['id']}/nominations",
        json={"title": "Прибытие", "year": 2017, "proposed_by": member["id"]},
    )
    assert other_year.status_code == 201  # другой год — другой фильм


@pytest.mark.parametrize("status", ["draft", "closed", "cancelled"])
def test_nomination_requires_open(client, meeting_factory, member_factory, status):
    meeting = meeting_factory(opened=status != "draft")
    if status == "closed":
        client.post(f"/api/meetings/{meeting['id']}/close")
    elif status == "cancelled":
        client.post(f"/api/meetings/{meeting['id']}/cancel")

    member = member_factory()
    resp = client.post(
        f"/api/meetings/{meeting['id']}/nominations",
        json={"title": "Прибытие", "year": 2016, "proposed_by": member["id"]},
    )
    assert_error(resp, 409, "meeting_not_open")  # R13


def test_nomination_after_deadline(client, meeting_factory, member_factory):
    meeting = meeting_factory(opened=True, deadline_hours=-1)  # дедлайн час назад
    member = member_factory()
    resp = client.post(
        f"/api/meetings/{meeting['id']}/nominations",
        json={"title": "Прибытие", "year": 2016, "proposed_by": member["id"]},
    )
    assert_error(resp, 409, "voting_deadline_passed")  # R14


def test_inactive_proposer_forbidden(client, meeting_factory, member_factory):
    meeting = meeting_factory(opened=True)
    inactive = member_factory(is_active=False)
    resp = client.post(
        f"/api/meetings/{meeting['id']}/nominations",
        json={"title": "Прибытие", "year": 2016, "proposed_by": inactive["id"]},
    )
    assert_error(resp, 403, "member_inactive")  # R5


def test_delete_nomination_without_votes(
    client, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])

    assert client.delete(f"/api/nominations/{nom['id']}").status_code == 204
    assert client.get(f"/api/meetings/{meeting['id']}/nominations").json() == []
    assert_error(client.delete(f"/api/nominations/{nom['id']}"), 404, "not_found")


def test_delete_nomination_with_votes_conflict(
    client, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])
    client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})

    assert_error(client.delete(f"/api/nominations/{nom['id']}"), 409, "nomination_has_votes")  # R8


@pytest.mark.parametrize(
    "overrides",
    [
        {"year": 1800},  # раньше первого фильма в истории (R12)
        {"year": 3000},  # дальше текущего года + 5 (R12)
        {"duration_min": 0},  # неположительная длительность (R12)
    ],
)
def test_nomination_validation(client, meeting_factory, member_factory, overrides):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    payload = {"title": "Прибытие", "year": 2016, "proposed_by": member["id"], **overrides}
    resp = client.post(f"/api/meetings/{meeting['id']}/nominations", json=payload)
    assert_error(resp, 422, "validation_error")


def test_votes_cascade_with_nomination(
    client, db_session, meeting_factory, member_factory, nomination_factory
):
    """R8 запрещает удаление через API, но ORM-каскад на уровне модели обязан работать."""
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])
    client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})

    obj = db_session.get(Nomination, nom["id"])
    db_session.delete(obj)  # каскад "all, delete-orphan" из шага 1
    db_session.commit()

    assert db_session.scalar(select(func.count(Vote.id))) == 0


def test_nomination_title_only_spaces(client, meeting_factory, member_factory):
    """Название из одних пробелов должно отклоняться, а не превращаться в пустое."""
    meeting = meeting_factory(opened=True)
    member = member_factory()
    resp = client.post(
        f"/api/meetings/{meeting['id']}/nominations",
        json={"title": "   ", "year": 2016, "proposed_by": member["id"]},
    )
    assert_error(resp, 422, "validation_error")


def test_delete_nomination_in_closed_meeting(
    client, meeting_factory, member_factory, nomination_factory
):
    """R8: после закрытия встречи номинации трогать нельзя, даже без голосов."""
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])
    client.post(f"/api/meetings/{meeting['id']}/close")

    assert_error(client.delete(f"/api/nominations/{nom['id']}"), 409, "meeting_not_open")
