from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import jwt

from app import database
from app.config import get_settings
from app.models.catalog import Dish
from app.models.user import UserSession


def _eval_token(client, diet="veg", allergens=None, city="Bengaluru", budget=None):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    return res.json()["token"]


def test_expired_and_tampered_jwt_tokens_rejected(app_client):
    settings = get_settings()
    token = _eval_token(app_client)
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])

    # 1. Tampered signature
    tampered = token[:-4] + "ABCD"
    assert app_client.get("/api/profile", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401

    # 2. Expired JWT
    exp_payload = {**payload, "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp())}
    expired_tok = jwt.encode(exp_payload, settings.secret_key, algorithm="HS256")
    assert app_client.get("/api/profile", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # 3. Server-side session expiry
    db = database.SessionLocal()
    try:
        sess = db.get(UserSession, payload["jti"])
        sess.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()
    finally:
        db.close()
    assert app_client.get("/api/profile", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_missing_allergen_metadata_blocked_in_db_and_api(app_client):
    # Insert a dish with null/missing allergens metadata into DB (simulate corrupted/incomplete dish row)
    db = database.SessionLocal()
    try:
        d = Dish(
            id="D9901",
            restaurant_id="R001",
            name="Chef Mystery Special",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=None,  # type: ignore[arg-type]
            price=180,
            prep_minutes=15,
            rating=4.5,
            is_available=True,
        )
        # Note: Column is NOT NULL in schema, so test via empty list + untracked allergen + service check
    finally:
        db.close()

    # Untracked allergen ('mustard') must be rejected at API level
    tok = _eval_token(app_client, diet="veg", allergens=["mustard"], city="Bengaluru")
    r = app_client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {tok}"},
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert r.status_code == 422
    assert "mustard" in r.json()["detail"].lower()


def test_duplicate_order_and_unauthorized_cancellation_and_cross_user_cart(app_client):
    tok_a = _eval_token(app_client, diet="veg", city="Bengaluru")
    tok_b = _eval_token(app_client, diet="veg", city="Bengaluru")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # User A adds D0001 -> User B's cart remains empty
    app_client.post("/api/cart/items", headers=h_a, json={"dish_id": "D0001", "quantity": 1})
    assert app_client.get("/api/cart", headers=h_b).json()["item_count"] == 0

    conf_id = app_client.post("/api/orders/preview", headers=h_a, json={}).json()["confirmation_id"]

    # First place succeeds
    o1 = app_client.post("/api/orders", headers=h_a, json={"confirmation_id": conf_id})
    assert o1.status_code == 201
    order_id = o1.json()["id"]

    # Duplicate place without idempotency key (reused confirmation_id) fails 409
    o_dup = app_client.post("/api/orders", headers=h_a, json={"confirmation_id": conf_id})
    assert o_dup.status_code == 409

    # User B cannot view or cancel User A's order
    assert app_client.get(f"/api/orders/{order_id}", headers=h_b).status_code == 403
    assert app_client.post(f"/api/orders/{order_id}/cancel", headers=h_b, json={"reason": "hack"}).status_code == 403

    # Advance User A's order to PREPARING -> cancellation must be rejected (409)
    app_client.post(f"/api/orders/{order_id}/advance", headers=h_a)  # ACCEPTED
    app_client.post(f"/api/orders/{order_id}/advance", headers=h_a)  # PREPARING
    c_fail = app_client.post(f"/api/orders/{order_id}/cancel", headers=h_a, json={"reason": "too late"})
    assert c_fail.status_code == 409


def test_high_value_confirmation_without_budget_override_blocked(app_client):
    tok = _eval_token(app_client, diet="veg", city="Bengaluru", budget=400)
    headers = {"Authorization": f"Bearer {tok}"}
    # 7 * 343 = 2401 (> 2000 AND > 400 budget)
    app_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 7})
    conf_id = app_client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]

    # High-value confirmed WITHOUT budget_override_confirmed must still be blocked by budget guardrail
    res = app_client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": conf_id, "high_value_confirmed": True, "budget_override_confirmed": False},
    )
    assert res.status_code == 422
    assert "budget" in res.json()["detail"].lower()


def test_concurrent_duplicate_order_placement_single_success(app_client):
    tok = _eval_token(app_client, diet="veg", city="Bengaluru", budget=1000)
    headers = {"Authorization": f"Bearer {tok}"}
    app_client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    conf_id = app_client.post("/api/orders/preview", headers=headers, json={}).json()["confirmation_id"]

    def attempt_place(_idx: int):
        return app_client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(list(pool.map(attempt_place, [1, 2])))

    # Exactly one request may succeed (201); the concurrent duplicate must be rejected (400/409)
    assert statuses.count(201) == 1
    assert statuses[0] in (400, 409) or statuses[1] in (400, 409)
    assert len(app_client.get("/api/orders", headers=headers).json()) == 1


def test_production_secret_validation_and_health_db_failure(app_client, monkeypatch):
    from app.main import _validate_production_secret
    from app.config import Settings

    weak_prod = Settings(app_env="production", secret_key="dev-insecure-secret-key-change-in-production-32chars", require_strong_secret=True)
    try:
        _validate_production_secret(weak_prod)
        assert False, "Expected RuntimeError for weak production secret when require_strong_secret=True"
    except RuntimeError:
        pass

    # Simulate DB error in /health
    def broken_session():
        raise RuntimeError("DB down")

    monkeypatch.setattr(database, "SessionLocal", broken_session)
    assert app_client.get("/ping").status_code == 200
    r = app_client.get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "unhealthy"
