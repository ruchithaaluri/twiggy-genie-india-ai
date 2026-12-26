def test_register_login_profile_logout_flow(app_client):
    reg_res = app_client.post(
        "/api/auth/register",
        json={
            "email": "ananya@example.com",
            "password": "StrongPassword123!",
            "name": "Ananya Rao",
            "delivery_address": "Indiranagar 100ft Rd, Bengaluru",
            "city": "Bengaluru",
            "diet": "vegetarian",  # should normalize to 'veg'
            "allergens": ["peanuts", "Dairy"],
            "default_budget": 450,
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_data = reg_res.json()
    token = reg_data["access_token"]
    assert reg_data["user"]["diet"] == "veg"
    assert reg_data["user"]["allergens"] == ["peanut", "dairy"]
    assert "password" not in reg_data["user"]
    assert "password_hash" not in reg_data["user"]

    headers = {"Authorization": f"Bearer {token}"}

    # Profile fetch
    me_res = app_client.get("/api/profile", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["name"] == "Ananya Rao"

    # Profile update
    upd_res = app_client.put(
        "/api/profile",
        headers=headers,
        json={"diet": "jain", "allergens": ["gluten"], "default_budget": 600},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["diet"] == "jain"
    assert upd_res.json()["allergens"] == ["gluten"]
    assert upd_res.json()["default_budget"] == 600

    # Logout revokes current token
    logout_res = app_client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    revoked_res = app_client.get("/api/profile", headers=headers)
    assert revoked_res.status_code == 401

    # Login creates a new valid token
    login_res = app_client.post(
        "/api/auth/login",
        json={"email": "ananya@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    new_token = login_res.json()["access_token"]
    assert new_token != token
    assert app_client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200


def test_eval_token_endpoint_contract(app_client):
    res = app_client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 500,
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert set(data.keys()) == {"token"}
    assert isinstance(data["token"], str) and len(data["token"]) > 20

    profile_res = app_client.get("/api/profile", headers={"Authorization": f"Bearer {data['token']}"})
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["diet"] == "veg"
    assert profile["allergens"] == ["peanut"]
    assert profile["city"] == "Bengaluru"
    assert profile["default_budget"] == 500
    assert profile["is_eval_user"] is True


def test_unauthenticated_access_rejected(app_client):
    assert app_client.get("/api/profile").status_code == 401
    assert app_client.get("/api/restaurants").status_code == 401
    assert app_client.get("/api/cart").status_code == 401
    assert app_client.get("/api/orders").status_code == 401
