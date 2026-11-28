def category_id(client, auth, name):
    cats = client.get("/categories", headers=auth).get_json()["categories"]
    return next(c["id"] for c in cats if c["name"] == name)


def spend(client, auth, cat, amount, date):
    client.post("/expenses", headers=auth, json={"amount": amount, "date": date, "category_id": cat})


def test_monthly_summary_with_budgets(client, auth):
    food = category_id(client, auth, "Food")
    transport = category_id(client, auth, "Transport")
    rent = category_id(client, auth, "Rent")

    client.put("/budgets", headers=auth, json={"category_id": food, "month": "2026-03", "limit": "100"})
    client.put("/budgets", headers=auth, json={"category_id": transport, "month": "2026-03", "limit": "50"})
    client.put("/budgets", headers=auth, json={"category_id": rent, "month": "2026-03", "limit": "800"})

    spend(client, auth, food, "70", "2026-03-02")
    spend(client, auth, food, "45.50", "2026-03-20")
    spend(client, auth, transport, "41", "2026-03-11")
    spend(client, auth, food, "500", "2026-04-01")  # different month, should be ignored

    report = client.get("/reports/monthly?month=2026-03", headers=auth).get_json()
    assert report["total_spent"] == "156.50"
    by_name = {c["category"]: c for c in report["categories"]}

    assert by_name["Food"]["status"] == "over"
    assert by_name["Food"]["remaining"] == "-15.50"
    assert by_name["Transport"]["status"] == "warning"
    assert by_name["Rent"]["status"] == "ok"
    assert by_name["Rent"]["spent"] == "0.00"
    assert report["over_budget"] == ["Food"]


def test_budget_upsert_replaces_limit(client, auth):
    food = category_id(client, auth, "Food")
    client.put("/budgets", headers=auth, json={"category_id": food, "month": "2026-03", "limit": "100"})
    client.put("/budgets", headers=auth, json={"category_id": food, "month": "2026-03", "limit": "150"})
    budgets = client.get("/budgets?month=2026-03", headers=auth).get_json()["budgets"]
    assert len(budgets) == 1
    assert budgets[0]["limit"] == "150.00"


def test_monthly_requires_valid_month(client, auth):
    assert client.get("/reports/monthly", headers=auth).status_code == 400
    assert client.get("/reports/monthly?month=2026-13", headers=auth).status_code == 400


def test_trend(client, auth):
    food = category_id(client, auth, "Food")
    spend(client, auth, food, "100", "2026-01-10")
    spend(client, auth, food, "150", "2026-02-10")
    spend(client, auth, food, "75", "2026-03-10")

    trend = client.get("/reports/trend?months=2", headers=auth).get_json()["trend"]
    assert [p["month"] for p in trend] == ["2026-02", "2026-03"]
    assert trend[0]["change"] is None
    assert trend[1]["change"] == -0.5


def test_csv_export_escapes_formulas(client, auth):
    food = category_id(client, auth, "Food")
    client.post(
        "/expenses",
        headers=auth,
        json={"amount": "5", "date": "2026-03-01", "category_id": food, "note": "=HYPERLINK(\"x\")"},
    )
    resp = client.get("/reports/export.csv", headers=auth)
    assert resp.mimetype == "text/csv"
    lines = resp.get_data(as_text=True).strip().splitlines()
    assert lines[0] == "date,category,amount,note"
    assert "'=HYPERLINK" in lines[1]
