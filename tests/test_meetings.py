import pytest

from tests.helpers import assert_error


@pytest.mark.parametrize("suffix", ["+00:00", ""])  # с таймзоной и наивное (считается UTC)
def test_create_meeting_draft(client, suffix):
    payload = {
        "title": "Субботний показ",
        "voting_deadline": "2026-12-18T20:00:00" + suffix,
        "scheduled_at": "2026-12-19T18:00:00" + suffix,
    }
    resp = client.post("/api/meetings", json=payload)
    assert resp.status_code == 201, resp.text
    meeting = resp.json()
    assert meeting["status"] == "draft"
    assert meeting["winner_nomination_id"] is None

    assert client.get(f"/api/meetings/{meeting['id']}").json()["id"] == meeting["id"]
    listed = client.get("/api/meetings", params={"status": "draft"}).json()
    assert [m["id"] for m in listed] == [meeting["id"]]


def test_deadline_after_screening_rejected(client):
    payload = {
        "title": "Плохая встреча",
        "voting_deadline": "2026-12-20T18:00:00Z",  # позже показа — нарушение R12
        "scheduled_at": "2026-12-19T18:00:00Z",
    }
    assert_error(client.post("/api/meetings", json=payload), 422, "validation_error")


def test_open_and_reopen(client, meeting_factory):
    meeting = meeting_factory()
    resp = client.post(f"/api/meetings/{meeting['id']}/open")
    assert resp.status_code == 200
    assert resp.json()["status"] == "open"
    assert_error(client.post(f"/api/meetings/{meeting['id']}/open"), 409, "meeting_not_draft")


def test_close_requires_open(client, meeting_factory):
    meeting = meeting_factory()  # draft
    assert_error(client.post(f"/api/meetings/{meeting['id']}/close"), 409, "meeting_not_open")


def test_cancel_flow(client, meeting_factory):
    meeting = meeting_factory(opened=True)
    resp = client.post(f"/api/meetings/{meeting['id']}/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
    assert_error(
        client.post(f"/api/meetings/{meeting['id']}/cancel"), 409, "meeting_not_cancellable"
    )


def test_meeting_not_found(client):
    assert_error(client.get("/api/meetings/999"), 404, "not_found")
