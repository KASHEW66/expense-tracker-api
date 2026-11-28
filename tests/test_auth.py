def test_register_creates_default_categories(client):
    resp = client.post("/auth/register", json={"email": "Ravi@Example.com", "password": "longenough"})
    assert resp.status_code == 201
    assert resp.get_json()["email"] == "ravi@example.com"

    token = client.post(
        "/auth/login", json={"email": "ravi@example.com", "password": "longenough"}
    ).get_json()["token"]
    cats = client.get("/categories", headers={"Authorization": f"Bearer {token}"}).get_json()
    assert {c["name"] for c in cats["categories"]} >= {"Food", "Rent", "Transport"}


def test_duplicate_email_rejected(client):
    body = {"email": "a@b.co", "password": "longenough"}
    client.post("/auth/register", json=body)
    assert client.post("/auth/register", json=body).status_code == 409


def test_register_validation(client):
    assert client.post("/auth/register", json={"email": "nope", "password": "longenough"}).status_code == 400
    assert client.post("/auth/register", json={"email": "a@b.co", "password": "short"}).status_code == 400
    assert client.post("/auth/register", data="not json").status_code == 400


def test_wrong_password(client):
    client.post("/auth/register", json={"email": "a@b.co", "password": "longenough"})
    resp = client.post("/auth/login", json={"email": "a@b.co", "password": "wrongpass"})
    assert resp.status_code == 401


def test_protected_routes_need_token(client):
    assert client.get("/expenses").status_code == 401
    assert client.get("/expenses", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.get("/expenses", headers={"Authorization": "Token abc"}).status_code == 401


def test_logout_revokes_token(client, auth):
    assert client.get("/expenses", headers=auth).status_code == 200
    assert client.post("/auth/logout", headers=auth).status_code == 204
    assert client.get("/expenses", headers=auth).status_code == 401


def test_expired_token(app, client):
    app.config["TOKEN_TTL_HOURS"] = -1
    client.post("/auth/register", json={"email": "a@b.co", "password": "longenough"})
    token = client.post("/auth/login", json={"email": "a@b.co", "password": "longenough"}).get_json()["token"]
    assert client.get("/expenses", headers={"Authorization": f"Bearer {token}"}).status_code == 401
