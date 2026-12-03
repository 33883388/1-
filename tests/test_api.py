import pytest
from fastapi.testclient import TestClient
from app.main import create_app

@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test.db"
    app = create_app(f"sqlite:///{db_path.as_posix()}")
    with TestClient(app) as test_client:
        yield test_client

def login(client, email="user@obyavo.ru", password="User123!"):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]

def auth(token):
    return {"Authorization": f"Bearer {token}"}

def ad_payload(**overrides):
    payload = {
        "title": "Тестовый велосипед для города",
        "description": "Подробное описание тестового объявления, состояние отличное, возможен осмотр.",
        "price": 12000,
        "location": "Москва",
        "contact_phone": "+7 900 123-45-67",
        "category_id": 3,
        "image_url": None,
    }
    payload.update(overrides)
    return payload

def test_health_and_seed_data(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert len(client.get("/api/categories").json()) == 6
    assert client.get("/api/ads").json()["total"] == 9

def test_register_login_and_duplicate_email(client):
    response = client.post("/api/auth/register", json={"email":"new@example.com","password":"Passw0rd!","display_name":"Новый пользователь"})
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "user"
    duplicate = client.post("/api/auth/register", json={"email":"new@example.com","password":"Passw0rd!","display_name":"Другой пользователь"})
    assert duplicate.status_code == 409
    assert client.get("/api/auth/me", headers=auth(response.json()["access_token"])).status_code == 200

def test_registration_validates_password_and_email(client):
    response = client.post("/api/auth/register", json={"email":"bad-email","password":"123","display_name":"A"})
    assert response.status_code == 422

def test_search_price_filter_and_pagination(client):
    response = client.get("/api/ads", params={"q":"велосипед","min_price":10000,"max_price":15000,"per_page":1})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["price"] == 12700
    assert data["pages"] == 1

def test_user_can_create_update_and_delete_own_ad(client):
    token = login(client)
    created = client.post("/api/ads", json=ad_payload(), headers=auth(token))
    assert created.status_code == 201, created.text
    ad_id = created.json()["id"]
    updated_payload = ad_payload(title="Обновлённый городской велосипед", price=10000)
    updated = client.put(f"/api/ads/{ad_id}", json=updated_payload, headers=auth(token))
    assert updated.status_code == 200
    assert updated.json()["price"] == 10000
    deleted = client.delete(f"/api/ads/{ad_id}", headers=auth(token))
    assert deleted.status_code == 200
    assert client.get(f"/api/ads/{ad_id}").status_code == 404

def test_owner_permissions_are_enforced(client):
    owner_token = login(client)
    other_token = login(client, "maria@obyavo.ru")
    created = client.post("/api/ads", json=ad_payload(), headers=auth(owner_token))
    ad_id = created.json()["id"]
    response = client.put(f"/api/ads/{ad_id}", json=ad_payload(title="Попытка чужого редактирования"), headers=auth(other_token))
    assert response.status_code == 403
    response = client.delete(f"/api/ads/{ad_id}", headers=auth(other_token))
    assert response.status_code == 403

def test_favorites_are_idempotent_and_removable(client):
    token = login(client)
    ad_id = client.get("/api/ads").json()["items"][0]["id"]
    assert client.post(f"/api/ads/{ad_id}/favorite", headers=auth(token)).status_code == 200
    assert client.post(f"/api/ads/{ad_id}/favorite", headers=auth(token)).status_code == 200
    assert len(client.get("/api/me/favorites", headers=auth(token)).json()) == 1
    assert client.delete(f"/api/ads/{ad_id}/favorite", headers=auth(token)).status_code == 200
    assert client.get("/api/me/favorites", headers=auth(token)).json() == []

def test_admin_can_moderate_and_user_cannot(client):
    user_token = login(client)
    ad_id = client.get("/api/ads").json()["items"][0]["id"]
    denied = client.get("/api/admin/stats", headers=auth(user_token))
    assert denied.status_code == 403
    admin_token = login(client, "admin@obyavo.ru", "Admin123!")
    allowed = client.get("/api/admin/stats", headers=auth(admin_token))
    assert allowed.status_code == 200
    changed = client.patch(f"/api/admin/ads/{ad_id}/status", json={"status":"blocked"}, headers=auth(admin_token))
    assert changed.status_code == 200
    assert client.get(f"/api/ads/{ad_id}").status_code == 404

def test_unauthorized_cannot_publish(client):
    response = client.post("/api/ads", json=ad_payload())
    assert response.status_code == 401
