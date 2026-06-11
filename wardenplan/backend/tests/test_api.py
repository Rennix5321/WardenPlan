"""
Тесты бэкенда — pytest + httpx
Покрытие: аутентификация, CRUD путешествий, права доступа
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.main import app
from backend.database import get_db
from backend.models.models import Base

# In-memory SQLite for tests
SQLALCHEMY_TEST_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_TEST_URL, connect_args={"check_same_thread": False})
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


# ---- Fixtures ----
@pytest.fixture
def registered_user():
    resp = client.post("/api/auth/register", json={
        "email": "test@example.com",
        "name": "Test User",
        "password": "testpass123"
    })
    return resp.json()


@pytest.fixture
def verified_user(registered_user):
    from backend.models.models import User
    db = TestingSession()
    user = db.query(User).filter(User.email == "test@example.com").first()
    user.is_verified = True
    db.commit()
    db.close()
    resp = client.post("/api/auth/login", json={
        "email": "test@example.com",
        "password": "testpass123"
    })
    return resp.json()


@pytest.fixture
def auth_headers(verified_user):
    return {"Authorization": f"Bearer {verified_user['access_token']}"}


# ======================================================
#  AUTH TESTS
# ======================================================
class TestAuth:
    def test_register_success(self):
        resp = client.post("/api/auth/register", json={
            "email": "newuser@example.com",
            "name": "New User",
            "password": "password123"
        })
        assert resp.status_code == 201
        assert "email" in resp.json()

    def test_register_duplicate_email(self, registered_user):
        resp = client.post("/api/auth/register", json={
            "email": "test@example.com",
            "name": "Another",
            "password": "pass123"
        })
        assert resp.status_code == 400
        assert "уже существует" in resp.json()["detail"]

    def test_register_weak_password(self):
        resp = client.post("/api/auth/register", json={
            "email": "weak@example.com",
            "name": "Weak",
            "password": "12"
        })
        assert resp.status_code == 422  # Pydantic validation

    def test_login_unverified(self, registered_user):
        resp = client.post("/api/auth/login", json={
            "email": "test@example.com",
            "password": "testpass123"
        })
        assert resp.status_code == 403

    def test_login_success(self, verified_user):
        assert "access_token" in verified_user
        assert verified_user["token_type"] == "bearer"

    def test_login_wrong_password(self, verified_user):
        resp = client.post("/api/auth/login", json={
            "email": "test@example.com",
            "password": "wrongpassword"
        })
        assert resp.status_code == 401

    def test_get_profile_authenticated(self, auth_headers):
        resp = client.get("/api/users/me", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["email"] == "test@example.com"

    def test_get_profile_unauthenticated(self):
        resp = client.get("/api/users/me")
        assert resp.status_code == 403  # No bearer token


# ======================================================
#  TRIPS TESTS
# ======================================================
class TestTrips:
    def test_create_trip(self, auth_headers):
        resp = client.post("/api/trips/", json={
            "name": "Тест поездка",
            "description": "Описание",
            "start_date": "2025-09-01",
            "end_date": "2025-09-10"
        }, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Тест поездка"
        assert data["owner_id"] is not None
        return data["id"]

    def test_get_trips_empty(self, auth_headers):
        resp = client.get("/api/trips/", headers=auth_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_create_and_get_trip(self, auth_headers):
        create_resp = client.post("/api/trips/", json={
            "name": "My Trip",
            "start_date": "2025-10-01",
            "end_date": "2025-10-07"
        }, headers=auth_headers)
        trip_id = create_resp.json()["id"]

        get_resp = client.get(f"/api/trips/{trip_id}", headers=auth_headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == trip_id

    def test_update_trip(self, auth_headers):
        trip_id = client.post("/api/trips/", json={
            "name": "Old Name",
            "start_date": "2025-08-01",
            "end_date": "2025-08-05"
        }, headers=auth_headers).json()["id"]

        resp = client.put(f"/api/trips/{trip_id}", json={
            "name": "New Name"
        }, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["name"] == "New Name"

    def test_delete_trip(self, auth_headers):
        trip_id = client.post("/api/trips/", json={
            "name": "To Delete",
            "start_date": "2025-07-01",
            "end_date": "2025-07-05"
        }, headers=auth_headers).json()["id"]

        resp = client.delete(f"/api/trips/{trip_id}", headers=auth_headers)
        assert resp.status_code == 204

        get_resp = client.get(f"/api/trips/{trip_id}", headers=auth_headers)
        assert get_resp.status_code == 404

    def test_access_denied_unauthenticated(self):
        resp = client.get("/api/trips/")
        assert resp.status_code == 403

    def test_trip_not_found(self, auth_headers):
        resp = client.get("/api/trips/nonexistent-id", headers=auth_headers)
        assert resp.status_code == 404


# ======================================================
#  WAYPOINTS TESTS
# ======================================================
class TestWaypoints:
    def get_trip_id(self, auth_headers):
        return client.post("/api/trips/", json={
            "name": "WP Test Trip",
            "start_date": "2025-09-01",
            "end_date": "2025-09-10"
        }, headers=auth_headers).json()["id"]

    def test_add_waypoint(self, auth_headers):
        trip_id = self.get_trip_id(auth_headers)
        resp = client.post(f"/api/trips/{trip_id}/waypoints/", json={
            "name": "Эрмитаж",
            "latitude": 59.9398,
            "longitude": 30.3146,
            "stay_duration": 120
        }, headers=auth_headers)
        assert resp.status_code == 201
        assert resp.json()["name"] == "Эрмитаж"

    def test_waypoint_validates_coordinates(self, auth_headers):
        trip_id = self.get_trip_id(auth_headers)
        resp = client.post(f"/api/trips/{trip_id}/waypoints/", json={
            "name": "Bad",
            "latitude": 999,  # invalid
            "longitude": 30.0
        }, headers=auth_headers)
        assert resp.status_code == 422

    def test_delete_waypoint(self, auth_headers):
        trip_id = self.get_trip_id(auth_headers)
        wp_id = client.post(f"/api/trips/{trip_id}/waypoints/", json={
            "name": "To Delete",
            "latitude": 59.0,
            "longitude": 30.0
        }, headers=auth_headers).json()["id"]

        resp = client.delete(f"/api/trips/{trip_id}/waypoints/{wp_id}", headers=auth_headers)
        assert resp.status_code == 204


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
