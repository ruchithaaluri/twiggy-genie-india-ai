from datetime import time

from app.services.eta_service import is_within_open_hours


def _get_eval_headers(client, diet="nonveg", allergens=None, city="Bengaluru", budget=None):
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


def test_operating_hours_parser():
    assert is_within_open_hours("10:00-23:00", time(12, 0)) is True
    assert is_within_open_hours("10:00-23:00", time(9, 30)) is False
    # Overnight window
    assert is_within_open_hours("18:00-02:00", time(23, 30)) is True
    assert is_within_open_hours("18:00-02:00", time(1, 15)) is True
    assert is_within_open_hours("18:00-02:00", time(14, 0)) is False


def test_dataset_imported_and_full_order_lifecycle(app_client):
    headers = _get_eval_headers(app_client, diet="nonveg", city="Bengaluru")

    # Search restaurants in Bengaluru
    rest_res = app_client.get("/api/restaurants?city=Bengaluru&limit=30", headers=headers)
    assert rest_res.status_code == 200
    rests = rest_res.json()
    assert len(rests) > 0
    assert all(r["is_open"] is True for r in rests)

    # R001 menu retrieval (explicitly mentioned in dataset README)
    menu_res = app_client.get("/api/restaurants/R001/menu", headers=headers)
    assert menu_res.status_code == 200
    menu = menu_res.json()
    assert menu["restaurant"]["id"] == "R001"
    assert len(menu["dishes"]) == 25

    # Add D0001 (Mysore Masala Dosa) to cart
    cart_res = app_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    assert cart_res.status_code == 200
    cart = cart_res.json()
    assert cart["restaurant_id"] == "R001"
    assert cart["item_count"] == 1
    assert cart["subtotal"] == 343
    assert cart["total_amount"] > 343

    # Update quantity to 2
    upd_res = app_client.patch("/api/cart/items/D0001", headers=headers, json={"quantity": 2})
    assert upd_res.status_code == 200
    assert upd_res.json()["item_count"] == 2
    assert upd_res.json()["subtotal"] == 686
    assert upd_res.json()["delivery_fee"] == 0  # Free delivery >= 499

    # Preview order -> get confirmation_id
    prev_res = app_client.post("/api/orders/preview", headers=headers, json={})
    assert prev_res.status_code == 200
    preview = prev_res.json()
    conf_id = preview["confirmation_id"]
    assert conf_id.startswith("CONF-")

    # Place order
    order_res = app_client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": conf_id, "idempotency_key": "idem-1"},
    )
    assert order_res.status_code == 201, order_res.text
    order = order_res.json()
    assert order["status"] == "PLACED"
    order_id = order["id"]

    # Idempotency returns same order
    order_res2 = app_client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": conf_id, "idempotency_key": "idem-1"},
    )
    assert order_res2.status_code == 201
    assert order_res2.json()["id"] == order_id

    # Advance through lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    expected_states = ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    for st in expected_states:
        adv = app_client.post(f"/api/orders/{order_id}/advance", headers=headers)
        assert adv.status_code == 200
        assert adv.json()["status"] == st

    # Cannot cancel delivered order
    cancel_res = app_client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
        json={"reason": "Too late"},
    )
    assert cancel_res.status_code == 409


def test_order_cancellation_in_placed_state(app_client):
    headers = _get_eval_headers(app_client, diet="veg", city="Bengaluru")
    app_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    conf_id = app_client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]
    order_id = app_client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id}).json()["id"]

    cancel_res = app_client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
        json={"reason": "Changed my mind"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"
    assert cancel_res.json()["cancellation_reason"] == "Changed my mind"
