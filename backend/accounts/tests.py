from django.test import TestCase
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = "Simmer-Test-123"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user("cook", "cook@example.com", PASSWORD)


def login(client, username="cook", password=PASSWORD):
    return client.post("/api/auth/token/", {"username": username, "password": password}, format="json")


def test_register_creates_user_with_hashed_password(client, db):
    res = client.post(
        "/api/auth/register/",
        {"username": "newcook", "email": "New@Example.com", "password": PASSWORD},
        format="json",
    )
    assert res.status_code == 201
    assert "password" not in res.json()  # never echoed back

    created = User.objects.get(username="newcook")
    assert created.password != PASSWORD  # stored hashed, not as typed
    assert created.check_password(PASSWORD)
    assert created.email == "new@example.com"


def test_register_rejects_weak_password(client, db):
    res = client.post(
        "/api/auth/register/",
        {"username": "weak", "email": "weak@example.com", "password": "password"},
        format="json",
    )
    assert res.status_code == 400
    assert "password" in res.json()


def test_register_rejects_duplicate_email(client, user):
    res = client.post(
        "/api/auth/register/",
        {"username": "copycat", "email": "COOK@example.com", "password": PASSWORD},
        format="json",
    )
    assert res.status_code == 400
    assert "email" in res.json()


def test_login_returns_both_tokens(client, user):
    res = login(client)
    assert res.status_code == 200
    assert {"access", "refresh"} <= res.json().keys()


def test_login_with_wrong_password_is_401(client, user):
    assert login(client, password="wrong").status_code == 401


def test_me_requires_a_token(client, db):
    assert client.get("/api/auth/me/").status_code == 401


def test_me_returns_the_token_owner(client, user):
    access = login(client).json()["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    res = client.get("/api/auth/me/")
    assert res.status_code == 200
    assert res.json()["username"] == "cook"


def test_refresh_returns_new_access_token(client, user):
    refresh = login(client).json()["refresh"]
    res = client.post("/api/auth/token/refresh/", {"refresh": refresh}, format="json")
    assert res.status_code == 200
    assert "access" in res.json()
