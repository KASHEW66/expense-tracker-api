import pytest

from expense_tracker import create_app
from expense_tracker.db import init_db


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite")})
    with app.app_context():
        init_db()
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


def register_and_login(client, email="asha@example.com", password="correct-horse"):
    client.post("/auth/register", json={"email": email, "password": password})
    resp = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {resp.get_json()['token']}"}


@pytest.fixture
def auth(client):
    return register_and_login(client)


@pytest.fixture
def food_id(client, auth):
    cats = client.get("/categories", headers=auth).get_json()["categories"]
    return next(c["id"] for c in cats if c["name"] == "Food")
