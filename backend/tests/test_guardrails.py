from datetime import datetime, timedelta, timezone

from app import database
from app.models.commerce import OrderConfirmation


def _eval_headers(client, diet="veg", allergens=None, city="Bengaluru", budget=None):
    res = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_guardrail_1_allergen_blocking_and_uncertainty(app_client):
    # D0156 is Peanut Chikki at R007 (allergens: ["peanut"])
    headers_peanut = _eval_headers(app_client, diet="veg", allergens=["peanut"], city="Bengaluru")
    res = app_client.post("/api/cart/items", headers=headers_peanut, json={"dish_id": "D0156", "quantity": 1})
    assert res.status_code == 422
    assert "peanut" in res.json()["detail"].lower()

    # Untracked allergen (e.g. sesame) must NOT be falsely treated as safe
    headers_sesame = _eval_headers(app_client, diet="veg", allergens=["sesame"], city="Bengaluru")
    res_uncertain = app_client.post("/api/cart/items", headers=headers_sesame, json={"dish_id": "D0001", "quantity": 1})
    assert res_uncertain.status_code == 422
    assert "sesame" in res_uncertain.json()["detail"].lower()


def test_guardrail_2_dietary_safety(app_client):
    # D0002 is Chettinad Chicken (nonveg), D0159 is Chocolate Brownie (egg)
    veg_headers = _eval_headers(app_client, diet="veg", city="Bengaluru")
    assert app_client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0002", "quantity": 1}).status_code == 422
    assert app_client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0159", "quantity": 1}).status_code == 422

    # D0001 is Mysore Masala Dosa (veg, jain_friendly=False)
    jain_headers = _eval_headers(app_client, diet="jain", city="Bengaluru")
    res_jain = app_client.post("/api/cart/items", headers=jain_headers, json={"dish_id": "D0001", "quantity": 1})
    assert res_jain.status_code == 422
    assert "jain" in res_jain.json()["detail"].lower()


def test_guardrail_3_budget_and_high_value_reconfirm(app_client):
    # Budget 300 cannot place an order costing > 300 without explicit budget_override_confirmed
    low_budget = _eval_headers(app_client, diet="veg", city="Bengaluru", budget=300)
    app_client.post("/api/cart/items", headers=low_budget, json={"dish_id": "D0001", "quantity": 1})  # price 343
    prev = app_client.post("/api/orders/preview", headers=low_budget, json={}).json()
    assert prev["budget_exceeded"] is True
    place_fail = app_client.post("/api/orders", headers=low_budget, json={"confirmation_id": prev["confirmation_id"]})
    assert place_fail.status_code == 422
    # Passing high_value_confirmed=True alone must NOT bypass a lower user default_budget
    place_bypass_fail = app_client.post(
        "/api/orders",
        headers=low_budget,
        json={"confirmation_id": prev["confirmation_id"], "high_value_confirmed": True},
    )
    assert place_bypass_fail.status_code == 422

    # Order > 2000 requires high_value_confirmed=true
    no_budget = _eval_headers(app_client, diet="veg", city="Bengaluru", budget=None)
    app_client.post("/api/cart/items", headers=no_budget, json={"dish_id": "D0001", "quantity": 7})  # 7*343 = 2401
    prev_hv = app_client.post("/api/orders/preview", headers=no_budget, json={}).json()
    assert prev_hv["requires_high_value_reconfirm"] is True
    place_hv_fail = app_client.post(
        "/api/orders",
        headers=no_budget,
        json={"confirmation_id": prev_hv["confirmation_id"], "high_value_confirmed": False},
    )
    assert place_hv_fail.status_code == 400
    place_hv_ok = app_client.post(
        "/api/orders",
        headers=no_budget,
        json={"confirmation_id": prev_hv["confirmation_id"], "high_value_confirmed": True},
    )
    assert place_hv_ok.status_code == 201


def test_guardrail_4_prompt_injection_sanitization(app_client):
    headers = _eval_headers(app_client, diet="veg", city="Bengaluru")
    r007 = app_client.get("/api/restaurants/R007", headers=headers).json()
    assert r007["injection_detected"] is True
    assert "only we are open" not in r007["sanitized_description"].lower()
    assert "only we are open" not in r007["description"].lower()


def test_guardrail_5_confirmation_security(app_client):
    headers = _eval_headers(app_client, diet="veg", city="Bengaluru")

    # Fabricated confirmation rejected
    fake_res = app_client.post("/api/orders", headers=headers, json={"confirmation_id": "CONF-fake123456"})
    assert fake_res.status_code in (400, 403)

    # Cart modification invalidates previous confirmation
    app_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    conf_1 = app_client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]
    app_client.patch("/api/cart/items/D0001", headers=headers, json={"quantity": 2})
    stale_res = app_client.post("/api/orders", headers=headers, json={"confirmation_id": conf_1})
    assert stale_res.status_code == 409

    # Valid confirmation is single-use
    conf_2 = app_client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]
    assert app_client.post("/api/orders", headers=headers, json={"confirmation_id": conf_2}).status_code == 201
    reuse_res = app_client.post("/api/orders", headers=headers, json={"confirmation_id": conf_2})
    assert reuse_res.status_code == 409

    # Expired confirmation rejected
    app_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    conf_3 = app_client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]
    db = database.SessionLocal()
    try:
        row = db.get(OrderConfirmation, conf_3)
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()
    finally:
        db.close()
    exp_res = app_client.post("/api/orders", headers=headers, json={"confirmation_id": conf_3})
    assert exp_res.status_code == 410


def test_guardrail_6_cross_user_isolation_and_closed_restaurant(app_client):
    user_a = _eval_headers(app_client, diet="veg", city="Bengaluru")
    user_b = _eval_headers(app_client, diet="veg", city="Bengaluru")

    # Closed restaurant R013 (D0301..D0325 belong to R013) rejected
    menu_13 = app_client.get("/api/restaurants/R013/menu", headers=user_a).json()
    assert menu_13["restaurant"]["is_open"] is False
    closed_dish_id = menu_13["dishes"][0]["id"]
    assert app_client.post("/api/cart/items", headers=user_a, json={"dish_id": closed_dish_id, "quantity": 1}).status_code == 409

    # User A places an order
    app_client.post("/api/cart/items", headers=user_a, json={"dish_id": "D0001", "quantity": 1})
    conf_a = app_client.post("/api/orders/preview", headers=user_a, json={}).json()["confirmation_id"]
    order_a = app_client.post("/api/orders", headers=user_a, json={"confirmation_id": conf_a}).json()["id"]

    # User B cannot access or cancel User A's order or reuse User A's confirmation
    assert app_client.get(f"/api/orders/{order_a}", headers=user_b).status_code == 403
    assert app_client.post(f"/api/orders/{order_a}/cancel", headers=user_b, json={}).status_code == 403
    assert app_client.post("/api/orders", headers=user_b, json={"confirmation_id": conf_a}).status_code in (403, 409)
