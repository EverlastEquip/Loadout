"""MS11 slice 5: inline customer creation (API side of the quick-add) (§5)."""

import json

import pytest

from loans.models import Customer

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_auth(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def test_create_customer(client_auth):
    resp = client_auth.post(
        "/api/customers/",
        data=json.dumps({"name": "Festival ApS", "contact": "book@festival.dk"}),
        content_type="application/json",
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Festival ApS"
    assert Customer.objects.filter(id=body["id"]).exists()
