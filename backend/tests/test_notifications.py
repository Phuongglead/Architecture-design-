"""UC23 Xem thông báo: deep links, list/mark-read, per-user scoping."""
from __future__ import annotations

from sqlalchemy import select

from app.application.notifications import chapter_route
from app.domain import Notification, User
from tests.conftest import auth_header


def test_chapter_route_uses_singular_segments():
    route = chapter_route(7, 42)
    assert route == "/teacher/course/7/chapter/42"
    assert "/courses/" not in route and "/chapters/" not in route


def test_notifications_list_mark_read_and_read_all(client, db_session):
    headers = auth_header(client, email="notify@test.edu")
    user = db_session.scalar(select(User).where(User.email == "notify@test.edu"))
    db_session.add_all([
        Notification(user_id=user.id, message="one", link_route=chapter_route(1, 1), read=False),
        Notification(user_id=user.id, message="two", link_route=None, read=False),
    ])
    db_session.commit()

    body = client.get("/api/v1/notifications", headers=headers).json()
    assert body["unread"] == 2
    nid = body["items"][0]["id"]
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=headers).status_code == 204
    assert client.get("/api/v1/notifications", headers=headers).json()["unread"] == 1

    assert client.post("/api/v1/notifications/read-all", headers=headers).status_code == 204
    assert client.get("/api/v1/notifications", headers=headers).json()["unread"] == 0


def test_notifications_are_user_scoped(client, db_session):
    auth_header(client, email="owner@test.edu")
    other = auth_header(client, email="other@test.edu")
    owner = db_session.scalar(select(User).where(User.email == "owner@test.edu"))
    n = Notification(user_id=owner.id, message="private", link_route=None, read=False)
    db_session.add(n)
    db_session.commit()

    assert client.get("/api/v1/notifications", headers=other).json()["items"] == []
    assert client.post(f"/api/v1/notifications/{n.id}/read", headers=other).status_code == 404
