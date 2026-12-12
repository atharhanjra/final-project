"""
Integration tests for the profile, password, and stats routes.
Uses the real PostgreSQL database (start it with: docker compose up -d db)
"""

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.models.user import User
from app.security import verify_password
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_tables():
    """Give every test empty tables."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def register(username="alice", password="secret123"):
    """Register a user."""
    user = {"username": username, "email": f"{username}@example.com", "password": password}
    return client.post("/users/register", json=user)


def login(email, password):
    """Try to log in and return the response."""
    return client.post("/users/login", json={"email": email, "password": password})


def auth_headers(username="alice", password="secret123"):
    """Register and log in a user, and return the header that carries their token."""
    register(username, password)
    token = login(f"{username}@example.com", password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- Profile page ----------

def test_profile_page_loads():
    """The profile page is served as HTML."""
    response = client.get("/profile")
    assert response.status_code == 200
    assert "My Profile" in response.text


# ---------- Update profile: positive ----------

def test_update_profile():
    """A user can change their username and email."""
    headers = auth_headers()
    response = client.put(
        "/users/me", json={"username": "alice2", "email": "alice2@example.com"}, headers=headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "alice2"
    assert data["email"] == "alice2@example.com"
    assert "password_hash" not in data


def test_update_profile_is_saved():
    """The change is saved: /users/me and the database show the new values."""
    headers = auth_headers()
    client.put("/users/me", json={"username": "alice2", "email": "alice2@example.com"}, headers=headers)

    assert client.get("/users/me", headers=headers).json()["username"] == "alice2"
    db = SessionLocal()
    user = db.query(User).filter(User.username == "alice2").first()
    db.close()
    assert user.email == "alice2@example.com"


def test_login_with_new_email_after_update():
    """After changing the email, the user logs in with the new email only."""
    headers = auth_headers()
    client.put("/users/me", json={"username": "alice", "email": "new@example.com"}, headers=headers)

    assert login("new@example.com", "secret123").status_code == 200
    assert login("alice@example.com", "secret123").status_code == 401


def test_update_profile_keep_same_values():
    """Saving the profile without changing anything still works."""
    headers = auth_headers()
    response = client.put(
        "/users/me", json={"username": "alice", "email": "alice@example.com"}, headers=headers
    )
    assert response.status_code == 200


# ---------- Update profile: negative ----------

@pytest.mark.parametrize("new_values", [
    {"username": "bob", "email": "alice@example.com"},   # bob's username is taken
    {"username": "alice", "email": "bob@example.com"},   # bob's email is taken
])
def test_update_profile_duplicate(new_values):
    """You can't take another user's username or email."""
    register("bob")
    headers = auth_headers("alice")
    response = client.put("/users/me", json=new_values, headers=headers)
    assert response.status_code == 400
    assert response.json()["error"] == "Username or email already registered"


@pytest.mark.parametrize("new_values", [
    {"username": "al", "email": "alice@example.com"},     # username too short
    {"username": "alice", "email": "not-an-email"},       # bad email
    {"username": "alice"},                                # email missing
])
def test_update_profile_invalid(new_values):
    """Invalid profile data is rejected with 400."""
    response = client.put("/users/me", json=new_values, headers=auth_headers())
    assert response.status_code == 400
    assert "error" in response.json()


def test_update_profile_requires_login():
    """Without a token, the profile can't be changed."""
    response = client.put("/users/me", json={"username": "alice2", "email": "a2@example.com"})
    assert response.status_code == 401


def test_update_profile_bad_token():
    """A fake token is rejected."""
    response = client.put(
        "/users/me",
        json={"username": "alice2", "email": "a2@example.com"},
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401
    assert response.json()["error"] == "Invalid or expired token"


# ---------- Change password: positive ----------

def test_change_password():
    """After a password change, the new password works and the old one doesn't."""
    headers = auth_headers()
    response = client.post(
        "/users/me/password",
        json={"current_password": "secret123", "new_password": "newsecret456"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Password changed successfully"

    assert login("alice@example.com", "newsecret456").status_code == 200
    assert login("alice@example.com", "secret123").status_code == 401


def test_change_password_is_hashed():
    """The new password is stored as a bcrypt hash, not plain text."""
    headers = auth_headers()
    client.post(
        "/users/me/password",
        json={"current_password": "secret123", "new_password": "newsecret456"},
        headers=headers,
    )
    db = SessionLocal()
    user = db.query(User).filter(User.username == "alice").first()
    db.close()
    assert user.password_hash != "newsecret456"
    assert verify_password("newsecret456", user.password_hash)


# ---------- Change password: negative ----------

def test_change_password_wrong_current():
    """A wrong current password is rejected, and the old password still works."""
    headers = auth_headers()
    response = client.post(
        "/users/me/password",
        json={"current_password": "wrongpass", "new_password": "newsecret456"},
        headers=headers,
    )
    assert response.status_code == 400
    assert response.json()["error"] == "Current password is incorrect"
    assert login("alice@example.com", "secret123").status_code == 200


def test_change_password_same_as_current():
    """The new password must be different from the current one."""
    response = client.post(
        "/users/me/password",
        json={"current_password": "secret123", "new_password": "secret123"},
        headers=auth_headers(),
    )
    assert response.status_code == 400
    assert "must be different" in response.json()["error"]


def test_change_password_too_short():
    """A new password under 8 characters is rejected."""
    response = client.post(
        "/users/me/password",
        json={"current_password": "secret123", "new_password": "short"},
        headers=auth_headers(),
    )
    assert response.status_code == 400


def test_change_password_requires_login():
    """Without a token, the password can't be changed."""
    response = client.post(
        "/users/me/password",
        json={"current_password": "secret123", "new_password": "newsecret456"},
    )
    assert response.status_code == 401


# ---------- Stats ----------

def add(headers, a, b, calc_type):
    """Add a calculation as the user whose token is in headers."""
    return client.post("/calculations", json={"a": a, "b": b, "type": calc_type}, headers=headers)


def test_stats_empty():
    """A new user has empty stats."""
    response = client.get("/calculations/stats", headers=auth_headers())
    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "by_type": {"Add": 0, "Sub": 0, "Multiply": 0, "Divide": 0},
        "average_result": None,
        "most_used": None,
    }


def test_stats_with_calculations():
    """Stats count the user's calculations and average the results."""
    headers = auth_headers()
    add(headers, 2, 3, "Add")         # 5
    add(headers, 10, 5, "Add")        # 15
    add(headers, 10, 4, "Divide")     # 2.5
    data = client.get("/calculations/stats", headers=headers).json()
    assert data["total"] == 3
    assert data["by_type"] == {"Add": 2, "Sub": 0, "Multiply": 0, "Divide": 1}
    assert data["average_result"] == 7.5
    assert data["most_used"] == "Add"


def test_stats_update_after_delete():
    """Stats change when a calculation is deleted."""
    headers = auth_headers()
    calc_id = add(headers, 2, 3, "Add").json()["id"]
    client.delete(f"/calculations/{calc_id}", headers=headers)
    assert client.get("/calculations/stats", headers=headers).json()["total"] == 0


def test_stats_only_count_own_calculations():
    """One user's calculations don't show up in another user's stats."""
    alice = auth_headers("alice")
    bob = auth_headers("bob")
    add(alice, 1, 1, "Add")
    add(alice, 2, 2, "Multiply")
    add(bob, 9, 3, "Divide")
    assert client.get("/calculations/stats", headers=alice).json()["total"] == 2
    assert client.get("/calculations/stats", headers=bob).json()["total"] == 1


def test_stats_requires_login():
    """Without a token, stats are not shown."""
    assert client.get("/calculations/stats").status_code == 401