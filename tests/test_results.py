from datetime import timedelta

from app.models import Nomination
from tests.helpers import assert_error


def test_live_results_leader_without_winner(
    client, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    alice = member_factory(name="Алиса")
    bob = member_factory(name="Боб")
    arrival = nomination_factory(meeting["id"], alice["id"], title="Прибытие", year=2016)
    dune = nomination_factory(meeting["id"], alice["id"], title="Дюна", year=2021)
    nomination_factory(meeting["id"], bob["id"], title="Сталкер", year=1979)  # без голосов

    for nom, member in [(arrival, alice), (arrival, bob), (dune, alice)]:
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})

    results = client.get(f"/api/meetings/{meeting['id']}/results").json()
    assert results["status"] == "open"
    assert results["winner"] is None  # у открытой встречи победителя ещё нет
    assert results["total_votes"] == 3
    assert results["voters"] == 2
    assert results["quorum_reached"] is True
    # фильм без голосов обязан быть в рейтинге (outerjoin), а не исчезнуть
    assert [(s["title"], s["votes"], s["position"]) for s in results["standings"]] == [
        ("Прибытие", 2, 1),
        ("Дюна", 1, 2),
        ("Сталкер", 0, 3),
    ]


def test_close_persists_winner(client, meeting_factory, member_factory, nomination_factory):
    meeting = meeting_factory(opened=True)
    alice = member_factory(name="Алиса")
    bob = member_factory(name="Боб")
    arrival = nomination_factory(meeting["id"], alice["id"], title="Прибытие", year=2016)
    dune = nomination_factory(meeting["id"], alice["id"], title="Дюна", year=2021)

    for nom, member in [(arrival, alice), (arrival, bob), (dune, alice)]:
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})

    resp = client.post(f"/api/meetings/{meeting['id']}/close")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "closed"
    assert body["winner"]["nomination_id"] == arrival["id"]
    assert body["winner"]["votes"] == 2

    stored = client.get(f"/api/meetings/{meeting['id']}").json()
    assert stored["status"] == "closed"
    assert stored["winner_nomination_id"] == arrival["id"]


def test_tie_break_earlier_nomination_wins(
    client, db_session, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    alice = member_factory(name="Алиса")
    bob = member_factory(name="Боб")
    first = nomination_factory(meeting["id"], alice["id"], title="Фильм А", year=2001)
    second = nomination_factory(meeting["id"], bob["id"], title="Фильм Б", year=2002)

    client.post(f"/api/nominations/{first['id']}/votes", json={"member_id": alice["id"]})
    client.post(f"/api/nominations/{second['id']}/votes", json={"member_id": bob["id"]})

    # Ничья 1:1. Сдвигаем created_at "Фильма Б" раньше — доказываем, что решает
    # время номинации (R9), а не порядок id
    obj_a = db_session.get(Nomination, first["id"])
    obj_b = db_session.get(Nomination, second["id"])
    obj_b.created_at = obj_a.created_at - timedelta(minutes=5)
    db_session.commit()

    body = client.post(f"/api/meetings/{meeting['id']}/close").json()
    assert body["winner"]["nomination_id"] == second["id"]


def test_quorum_not_reached_single_voter(
    client, meeting_factory, member_factory, nomination_factory
):
    meeting = meeting_factory(opened=True)
    member = member_factory()
    noms = [
        nomination_factory(meeting["id"], member["id"], title=f"Фильм {i}", year=2000 + i)
        for i in range(3)
    ]
    for nom in noms:
        client.post(f"/api/nominations/{nom['id']}/votes", json={"member_id": member["id"]})

    body = client.post(f"/api/meetings/{meeting['id']}/close").json()
    assert body["total_votes"] == 3
    assert body["voters"] == 1  # один человек с тремя голосами — не кворум (R10)
    assert body["quorum_reached"] is False
    assert body["winner"] is None

    stored = client.get(f"/api/meetings/{meeting['id']}").json()
    assert stored["winner_nomination_id"] is None


def test_close_empty_meeting(client, meeting_factory):
    meeting = meeting_factory(opened=True)
    resp = client.post(f"/api/meetings/{meeting['id']}/close")
    assert resp.status_code == 200
    body = resp.json()
    assert body["standings"] == []
    assert body["winner"] is None
    assert body["quorum_reached"] is False


def test_reclose_conflict(client, meeting_factory):
    meeting = meeting_factory(opened=True)
    assert client.post(f"/api/meetings/{meeting['id']}/close").status_code == 200
    assert_error(
        client.post(f"/api/meetings/{meeting['id']}/close"), 409, "meeting_not_open"
    )  # R11
