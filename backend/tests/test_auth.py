"""Auth, password policy, and RBAC enforcement tests (FR-01..FR-12)."""
from __future__ import annotations

from tests.conftest import auth_header, register


def test_register_and_login(client):
    r = register(client, role="student", email="s1@test.edu")
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["role"] == "student"
    assert body["access_token"]

    r2 = client.post("/api/v1/auth/login", json={"email": "s1@test.edu", "password": "Passw0rd"})
    assert r2.status_code == 200


def test_duplicate_email_rejected(client):
    register(client, role="student", email="dup@test.edu")
    r = register(client, role="student", email="dup@test.edu")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


def test_weak_password_rejected(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"name": "x", "email": "weak@test.edu", "password": "short", "role": "student"},
    )
    assert r.status_code == 422


def test_invalid_credentials(client):
    register(client, role="student", email="real@test.edu")
    r = client.post("/api/v1/auth/login", json={"email": "real@test.edu", "password": "WrongPass9"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_credentials"


def test_missing_token_returns_401(client):
    r = client.get("/api/v1/courses")
    assert r.status_code == 401


def test_student_cannot_access_teacher_route(client):
    hdr = auth_header(client, role="student", email="stu@test.edu")
    r = client.get("/api/v1/courses", headers=hdr)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_teacher_cannot_access_student_route(client):
    hdr = auth_header(client, role="teacher", email="tch@test.edu")
    r = client.get("/api/v1/dashboard", headers=hdr)
    assert r.status_code == 403


def test_profile_update(client):
    hdr = auth_header(client, role="student", email="prof@test.edu")
    r = client.patch("/api/v1/auth/me", headers=hdr, json={"name": "New Name"})
    assert r.status_code == 200
    assert r.json()["name"] == "New Name"
