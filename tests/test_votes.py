from datetime import UTC, datetime, timedelta

import pytest

from app.models import Meeting
from tests.helpers import assert_error


def test_cast_vote_success(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])

    resp = client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["votes_used"] == 1
    assert body["votes_limit"] == 3

    items = client.get(f"/api/meetings/{meeting['id']}/nominations").json()
    assert items[0]["votes_count"] == 1


def test_duplicate_vote(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])

    assert (
        client.post(
            f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]}
        ).status_code
        == 201
    )
    assert_error(
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]}),
        409,
        "already_voted",  # R4
    )


def test_vote_limit_per_member(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    alice = member_factory(name="Алиса")
    bob = member_factory(name="Боб")
    noms = [
        nomination_factory(meeting["id"], alice["id"], title=f"Фильм {i}", year=2000 + i)
        for i in range(4)
    ]

    for nom in noms[:3]:
        assert (
            client.post(
                f"/api/nominations/{nom['id']}/votes", json={"member_id": alice["id"]}
            ).status_code
            == 201
        )

    assert_error(
        client.post(f"/api/nominations/{noms[3]['id']}/votes", json={"member_id": alice["id"]}),
        409,
        "vote_limit_exceeded",  # R3
    )
    # лимит персональный: второй участник голосует свободно
    assert (
        client.post(
            f"/api/nominations/{noms[3]['id']}/votes", json={"member_id": bob["id"]}
        ).status_code
        == 201
    )


def test_vote_after_deadline(
    client, db_session, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])

    # Сдвигаем дедлайн в прошлое: номинацию после дедлайна не создать (R14),
    # поэтому готовим сценарий «фильм номинирован, потом срок истёк»
    obj = db_session.get(Meeting, meeting["id"])
    obj.voting_deadline = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=1)
    db_session.commit()

    assert_error(
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]}),
        409,
        "voting_deadline_passed",  # R2
    )


@pytest.mark.parametrize("action", ["close", "cancel"])
def test_vote_requires_open(client, meeting_factory, member_factory, nomination_factory, action):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])
    client.post(f"/api/meetings/{meeting['id']}/{action}")

    assert_error(
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]}),
        409,
        "meeting_not_open",  # R1
    )


def test_inactive_member_cannot_vote(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    proposer = member_factory()
    inactive = member_factory(is_active=False)
    nom = nomination_factory(meeting["id"], proposer["id"])

    assert_error(
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": inactive["id"]}),
        403,
        "member_inactive",  # R5
    )


def test_revoke_frees_vote_slot(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    noms = [
        nomination_factory(meeting["id"], member["id"], title=f"Фильм {i}", year=2000 + i)
        for i in range(3)
    ]
    for nom in noms:
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})

    url = f"/api/nominations/{noms[1]['id']}/votes/{member['id']}"
    assert client.delete(url).status_code == 204  # R6: отзыв пока открыто

    resp = client.post(f"/api/nominations/{noms[1]['id']}/votes", json={"member_id": member["id"]})
    assert resp.status_code == 201
    assert resp.json()["votes_used"] == 3  # слот вернулся участнику


def test_revoke_after_close_conflict(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])
    client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})
    client.post(f"/api/meetings/{meeting['id']}/close")

    assert_error(
        client.delete(f"/api/nominations/{nom['id']}/votes/{member['id']}"),
        409,
        "meeting_not_open",  # R6
    )


def test_revoke_missing_vote(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])

    assert_error(
        client.delete(f"/api/nominations/{nom['id']}/votes/{member['id']}"),
        404,
        "vote_not_found",
    )


def test_vote_unknown_entities(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    nom = nomination_factory(meeting["id"], member["id"])

    assert_error(
        client.post("/api/nominations/999/votes", json={"member_id": member["id"]}),
        404,
        "not_found",
    )
    assert_error(
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": 999}),
        404,
        "not_found",
    )
