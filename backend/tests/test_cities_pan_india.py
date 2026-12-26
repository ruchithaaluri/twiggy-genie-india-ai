def test_pan_india_cities_catalog_state_grouping_and_andhra_pradesh_active(app_client):
    res = app_client.get("/api/cities")
    assert res.status_code == 200, res.text
    data = res.json()

    # 6 original competition hubs + 6 Andhra Pradesh cities = 12 active hubs, 138 restaurants
    assert data["active_city_count"] == 12
    assert data["total_restaurants"] == 138
    assert data["total_cities"] >= 68

    state_names = {s["state"]: [c["city"] for c in s["cities"]] for s in data["states"]}
    assert "Andhra Pradesh" in state_names
    ap_cities = ("Visakhapatnam", "Vijayawada", "Guntur", "Tirupati", "Nellore", "Kakinada")
    for ap_city in ap_cities:
        assert ap_city in state_names["Andhra Pradesh"]

    active_map = {c["city"]: c["restaurant_count"] for c in data["active_cities"]}
    for orig in ("Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"):
        assert active_map[orig] == 20
    for ap_city in ap_cities:
        assert active_map[ap_city] == 3

    # Verify search filtering by city name shows Andhra Pradesh city supported
    res_q = app_client.get("/api/cities?query=Vijayawada").json()
    assert len(res_q["states"]) == 1
    assert res_q["states"][0]["cities"][0]["city"] == "Vijayawada"
    assert res_q["states"][0]["cities"][0]["supported"] is True
    assert res_q["states"][0]["cities"][0]["restaurant_count"] == 3


def test_andhra_pradesh_end_to_end_ordering_and_unsupported_city_fallback(app_client):
    # 1. Verify full ordering across Andhra Pradesh (e.g. Vijayawada + Genie + Guardrails)
    for ap_city in ("Visakhapatnam", "Vijayawada", "Guntur", "Tirupati", "Nellore", "Kakinada"):
        tok = app_client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": ["peanut"], "city": ap_city, "budget": 500},
        ).json()["token"]
        headers = {"Authorization": f"Bearer {tok}"}
        rests = app_client.get(f"/api/restaurants?city={ap_city}", headers=headers).json()
        assert len(rests) == 3, f"Expected 3 restaurants in {ap_city}"

    # Complete Genie multi-step order in Vijayawada (verifying veg + peanut exclusion + explicit confirmation)
    tok_vja = app_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Vijayawada", "budget": 400},
    ).json()["token"]
    h_vja = {"Authorization": f"Bearer {tok_vja}"}
    chat1 = app_client.post(
        "/api/chat/message",
        headers=h_vja,
        json={"message": "order punugulu in Vijayawada under 300"},
    ).json()
    assert chat1["pending_confirmation_id"] is not None
    cart = app_client.get("/api/cart", headers=h_vja).json()
    assert cart["diet_valid"] is True
    assert cart["allergen_valid"] is True
    assert cart["total_amount"] <= 300

    chat2 = app_client.post(
        "/api/chat/message",
        headers=h_vja,
        json={"message": "yes, confirm", "session_id": chat1["session_id"]},
    ).json()
    assert "ORD-" in chat2["message"]
    assert len(app_client.get("/api/orders", headers=h_vja).json()) == 1

    # 2. Verify unsupported city (e.g. Jaipur) still shows 0 fake restaurants & suggests nearest hub (Delhi)
    info_res = app_client.get("/api/cities?city=Jaipur").json()["selected_city_info"]
    assert info_res["city"] == "Jaipur"
    assert info_res["supported"] is False
    assert info_res["restaurant_count"] == 0
    assert info_res["nearest_active_cities"][0]["city"] == "Delhi"

    tok_jpr = app_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Jaipur", "budget": 500},
    ).json()["token"]
    h_jpr = {"Authorization": f"Bearer {tok_jpr}"}
    assert app_client.get("/api/restaurants", headers=h_jpr).json() == []
    chat_jpr = app_client.post(
        "/api/chat/message",
        headers=h_jpr,
        json={"message": "Find vegetarian restaurants near me"},
    ).json()
    assert "Jaipur" in chat_jpr["message"]
    assert "Delhi" in chat_jpr["message"]
    assert "don't have partner restaurants onboarded" in chat_jpr["message"]
