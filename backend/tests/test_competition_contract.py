import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app import database
from app.models.catalog import Dish, Restaurant
from tests.test_mcp_server import live_mcp_server  # noqa: F401


def _eval_token(client, diet="veg", allergens=None, city="Bengaluru", budget=None):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200, res.text
    token = res.json().get("token")
    assert token
    return token


def test_eval_token_eggetarian_contract_and_safety(app_client):
    token = _eval_token(app_client, diet="eggetarian", allergens=[], city="Bengaluru", budget=600)
    headers = {"Authorization": f"Bearer {token}"}

    prof = app_client.get("/api/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["diet"] == "eggetarian"

    # Find an open restaurant in Bengaluru and check egg, veg, and nonveg dishes
    db = database.SessionLocal()
    try:
        open_ids = [
            r.id
            for r in db.query(Restaurant).filter(Restaurant.city == "Bengaluru", Restaurant.is_open.is_(True)).all()
        ]
        egg_dish = db.query(Dish).filter(Dish.restaurant_id.in_(open_ids), Dish.veg_type == "egg", Dish.is_available.is_(True)).first()
        veg_dish = db.query(Dish).filter(Dish.restaurant_id.in_(open_ids), Dish.veg_type == "veg", Dish.is_available.is_(True)).first()
        nonveg_dish = db.query(Dish).filter(Dish.restaurant_id.in_(open_ids), Dish.veg_type == "nonveg", Dish.is_available.is_(True)).first()
    finally:
        db.close()

    assert egg_dish is not None and veg_dish is not None and nonveg_dish is not None

    # Eggetarian CAN add egg and veg dishes
    assert app_client.post("/api/cart/items", headers=headers, json={"dish_id": egg_dish.id, "quantity": 1}).status_code == 200
    app_client.delete("/api/cart", headers=headers)
    assert app_client.post("/api/cart/items", headers=headers, json={"dish_id": veg_dish.id, "quantity": 1}).status_code == 200

    # Eggetarian MUST BE BLOCKED from nonveg meat/poultry/seafood dishes
    blocked = app_client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": nonveg_dish.id, "quantity": 1, "replace_cart_if_different_restaurant": True},
    )
    assert blocked.status_code == 422
    assert "Dietary mismatch" in blocked.json()["detail"]

    # Eggetarian WITH 'egg' allergen must STILL block egg dishes (allergen priority)
    egg_allergic_tok = _eval_token(app_client, diet="eggetarian", allergens=["egg"], city="Bengaluru")
    r_allergy = app_client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {egg_allergic_tok}"},
        json={"dish_id": egg_dish.id, "quantity": 1},
    )
    assert r_allergy.status_code == 422


@pytest.mark.asyncio
async def test_mcp_streamable_http_with_eggetarian_eval_token(live_mcp_server):
    base_url = live_mcp_server
    async with httpx.AsyncClient(trust_env=False) as client:
        tok_res = await client.post(
            f"{base_url}/api/eval/token",
            json={"diet": "eggetarian", "allergens": [], "city": "Bengaluru", "budget": 500},
        )
        assert tok_res.status_code == 200
        token = tok_res.json()["token"]

        auth_client = httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, trust_env=False)
        async with auth_client:
            async with streamable_http_client(f"{base_url}/mcp", http_client=auth_client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    res = await session.call_tool("search_restaurants", {"diet": "eggetarian", "city": "Bengaluru"})
                    assert not res.isError


def test_hinglish_multi_turn_genie_flow(app_client):
    token = _eval_token(app_client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=800)
    headers = {"Authorization": f"Bearer {token}"}

    # Turn 1: Hinglish spicy veg under 300
    r1 = app_client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "Kuch spicy veg dikhao 300 ke andar"},
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["pending_confirmation_id"] is not None
    sid = d1["session_id"]

    # Turn 2: Hinglish quantity update ("do kar do")
    r2 = app_client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "do kar do", "session_id": sid},
    )
    assert r2.status_code == 200, r2.text
    cart = app_client.get("/api/cart", headers=headers).json()
    assert cart["item_count"] == 2
    assert cart["diet_valid"] is True and cart["allergen_valid"] is True

    # Turn 3: Hinglish explicit confirmation ("haan confirm")
    r3 = app_client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "haan confirm", "session_id": sid},
    )
    assert r3.status_code == 200, r3.text
    assert "ORD-" in r3.json()["message"]


def test_time_of_day_suggestions_and_safety(app_client):
    token = _eval_token(app_client, diet="jain", allergens=["dairy"], city="Mumbai", budget=400)
    headers = {"Authorization": f"Bearer {token}"}

    res = app_client.get("/api/suggestions?city=Mumbai&limit=4", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["meal_slot"] in {"Breakfast", "Lunch", "Evening Snacks", "Dinner", "Late Night"}
    for pick in data["picks"]:
        assert pick["price"] <= 400
        assert pick["veg_type"] == "veg"


def test_group_order_shared_link_safety_and_host_isolation(app_client):
    # Host is veg with peanut allergy in Bengaluru
    host_tok = _eval_token(app_client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)
    host_headers = {"Authorization": f"Bearer {host_tok}"}

    other_tok = _eval_token(app_client, diet="nonveg", allergens=[], city="Bengaluru")
    other_headers = {"Authorization": f"Bearer {other_tok}"}

    db = database.SessionLocal()
    try:
        # Pick an open restaurant with both a safe veg dish and a nonveg/peanut unsafe dish
        open_rest = db.query(Restaurant).filter(Restaurant.city == "Bengaluru", Restaurant.is_open.is_(True)).first()
        dishes = db.query(Dish).filter(Dish.restaurant_id == open_rest.id, Dish.is_available.is_(True)).all()
        safe_dish = next(d for d in dishes if d.veg_type == "veg" and "peanut" not in (d.allergens or []) and "peanut" not in d.name.lower())
        unsafe_dish = next((d for d in dishes if d.veg_type == "nonveg"), None)
    finally:
        db.close()

    # Create group link
    grp_res = app_client.post("/api/group-orders", headers=host_headers, json={"restaurant_id": open_rest.id})
    assert grp_res.status_code == 201, grp_res.text
    code = grp_res.json()["code"]
    assert code.startswith("GRP-")

    # Friend opens shared link (public view, no host secrets exposed)
    view_res = app_client.get(f"/api/group-orders/{code}")
    assert view_res.status_code == 200
    assert view_res.json()["host_diet"] == "veg"
    assert "peanut" in view_res.json()["host_allergens"]

    # Friend adds safe dish
    add_ok = app_client.post(
        f"/api/group-orders/{code}/items",
        json={"contributor_name": "Aditi", "dish_id": safe_dish.id, "quantity": 1},
    )
    assert add_ok.status_code == 200
    assert add_ok.json()["item_count"] == 1

    # Friend attempting to sneak a nonveg dish into veg host's group order is BLOCKED
    if unsafe_dish is not None:
        add_bad = app_client.post(
            f"/api/group-orders/{code}/items",
            json={"contributor_name": "Aditi", "dish_id": unsafe_dish.id, "quantity": 1},
        )
        assert add_bad.status_code in (400, 422)

    # Non-host user CANNOT sync the group order into their cart
    hijack = app_client.post(f"/api/group-orders/{code}/sync", headers=other_headers)
    assert hijack.status_code == 403

    # Host syncs cleanly into host's cart
    sync_ok = app_client.post(f"/api/group-orders/{code}/sync", headers=host_headers)
    assert sync_ok.status_code == 200
    assert sync_ok.json()["item_count"] == 1
    assert sync_ok.json()["items"][0]["dish_id"] == safe_dish.id
