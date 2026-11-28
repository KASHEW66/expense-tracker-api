from conftest import register_and_login


def add(client, auth, category_id, amount="10.00", date="2026-03-05", note=""):
    return client.post(
        "/expenses",
        headers=auth,
        json={"amount": amount, "date": date, "category_id": category_id, "note": note},
    )


def test_create_and_fetch(client, auth, food_id):
    resp = add(client, auth, food_id, amount=12.5, note="lunch")
    assert resp.status_code == 201
    created = resp.get_json()
    assert created["amount"] == "12.50"
    assert created["category"] == "Food"

    fetched = client.get(f"/expenses/{created['id']}", headers=auth).get_json()
    assert fetched == created


def test_amount_validation(client, auth, food_id):
    for bad in ["-5", "0", "abc", "1.234", True, "NaN", "1e20"]:
        assert add(client, auth, food_id, amount=bad).status_code == 400, bad


def test_date_validation(client, auth, food_id):
    assert add(client, auth, food_id, date="2026-02-30").status_code == 400
    assert add(client, auth, food_id, date="05/03/2026").status_code == 400


def test_missing_fields(client, auth):
    resp = client.post("/expenses", headers=auth, json={"amount": "5"})
    assert resp.status_code == 400
    assert set(resp.get_json()["details"]["missing"]) == {"date", "category_id"}


def test_cannot_use_another_users_category(client, auth, food_id):
    other = register_and_login(client, email="other@example.com")
    assert add(client, other, food_id).status_code == 404


def test_cannot_read_another_users_expense(client, auth, food_id):
    expense_id = add(client, auth, food_id).get_json()["id"]
    other = register_and_login(client, email="other@example.com")
    assert client.get(f"/expenses/{expense_id}", headers=other).status_code == 404
    assert client.delete(f"/expenses/{expense_id}", headers=other).status_code == 404


def test_filters_and_pagination(client, auth, food_id):
    for day in range(1, 26):
        add(client, auth, food_id, date=f"2026-03-{day:02d}")
    add(client, auth, food_id, date="2026-04-01")

    march = client.get("/expenses?from=2026-03-01&to=2026-03-31&per_page=10&page=3", headers=auth).get_json()
    assert march["total"] == 25
    assert len(march["expenses"]) == 5
    assert march["expenses"][0]["date"] == "2026-03-05"

    assert client.get("/expenses?per_page=500", headers=auth).status_code == 400
    assert client.get("/expenses?page=abc", headers=auth).status_code == 400


def test_patch_and_delete(client, auth, food_id):
    expense_id = add(client, auth, food_id).get_json()["id"]
    resp = client.patch(f"/expenses/{expense_id}", headers=auth, json={"amount": "99.99", "note": "fixed"})
    assert resp.get_json()["amount"] == "99.99"
    assert resp.get_json()["note"] == "fixed"

    assert client.patch(f"/expenses/{expense_id}", headers=auth, json={}).status_code == 400
    assert client.delete(f"/expenses/{expense_id}", headers=auth).status_code == 204
    assert client.get(f"/expenses/{expense_id}", headers=auth).status_code == 404


def test_category_in_use_cannot_be_deleted(client, auth, food_id):
    add(client, auth, food_id)
    resp = client.delete(f"/categories/{food_id}", headers=auth)
    assert resp.status_code == 409
    assert resp.get_json()["details"]["expense_count"] == 1
