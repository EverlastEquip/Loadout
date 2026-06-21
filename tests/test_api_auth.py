"""MS9.5 sub-milestone 1: API session auth and gating (addendum §3, §7)."""

import pytest

pytestmark = pytest.mark.django_db


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user(username="op", password="pw")


def test_me_requires_authentication(client):
    resp = client.get("/api/auth/me/")
    assert resp.status_code == 403


def test_me_sets_csrf_cookie_for_anonymous(client):
    resp = client.get("/api/auth/me/")
    # The CSRF cookie is primed even on the 403 so the SPA can POST login.
    assert "csrftoken" in resp.cookies


def test_login_logout_flow(client, user):
    # Bad credentials are rejected.
    bad = client.post(
        "/api/auth/login/",
        {"username": "op", "password": "wrong"},
        content_type="application/json",
    )
    assert bad.status_code == 400

    # Good credentials establish the session.
    ok = client.post(
        "/api/auth/login/",
        {"username": "op", "password": "pw"},
        content_type="application/json",
    )
    assert ok.status_code == 200
    assert ok.json()["username"] == "op"

    # me now returns the user.
    me = client.get("/api/auth/me/")
    assert me.status_code == 200
    assert me.json()["username"] == "op"

    # logout clears the session.
    out = client.post("/api/auth/logout/")
    assert out.status_code == 204
    assert client.get("/api/auth/me/").status_code == 403


def test_schema_endpoint(client, user):
    client.force_login(user)
    resp = client.get("/api/schema/")
    assert resp.status_code == 200
    assert "openapi" in resp.content.decode()[:200].lower()
