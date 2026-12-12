"""
Playwright tests for the profile page and the dashboard stats.
"""

import uuid

import pytest
import requests
from playwright.sync_api import expect

BASE_URL = "http://localhost:8000"
PASSWORD = "secret123"


def new_user():
    """Register a user with a username and email that haven't been used before."""
    tag = uuid.uuid4().hex[:8]
    user = {"username": f"user_{tag}", "email": f"user_{tag}@example.com", "password": PASSWORD}
    requests.post(f"{BASE_URL}/users/register", json=user)
    return user


def log_in_and_open(page, user, path):
    """Log in through the API, save the token in the browser, and open a page."""
    token = requests.post(
        f"{BASE_URL}/users/login", json={"email": user["email"], "password": user["password"]}
    ).json()["access_token"]
    page.goto(f"{BASE_URL}/login")
    page.evaluate("token => localStorage.setItem('token', token)", token)
    page.goto(f"{BASE_URL}{path}")


def open_profile(page, user):
    """Open the profile page as this user and wait for their details to load."""
    log_in_and_open(page, user, "/profile")
    expect(page.locator("#current-username")).to_have_text(user["username"])


def change_password_form(page, current, new, confirm):
    """Fill in and submit the change password form."""
    page.fill("#current-password", current)
    page.fill("#new-password", new)
    page.fill("#confirm-password", confirm)
    page.click("#password-form button[type=submit]")


def log_in_with_form(page, email, password):
    """Log in using the real login page."""
    page.goto(f"{BASE_URL}/login")
    page.fill("#email", email)
    page.fill("#password", password)
    page.click("button[type=submit]")


# ---------- Profile: positive ----------

@pytest.mark.e2e
def test_profile_shows_user_details(page, fastapi_server):
    """The profile page shows the logged-in user's username and email."""
    user = new_user()
    open_profile(page, user)
    expect(page.locator("#current-email")).to_have_text(user["email"])
    expect(page.locator("#username")).to_have_value(user["username"])


@pytest.mark.e2e
def test_update_profile(page, fastapi_server):
    """Changing the username shows a success message, and it is saved."""
    user = new_user()
    open_profile(page, user)
    new_name = user["username"] + "_new"

    page.fill("#username", new_name)
    page.click("#profile-form button[type=submit]")
    expect(page.locator("#message")).to_have_text("Profile updated.")
    expect(page.locator("#current-username")).to_have_text(new_name)

    # Reload to confirm the change was saved in the database
    page.reload()
    expect(page.locator("#current-username")).to_have_text(new_name)


@pytest.mark.e2e
def test_change_password_then_log_in_again(page, fastapi_server):
    """Full flow: change password, get logged out, log in with the new password."""
    user = new_user()
    open_profile(page, user)

    change_password_form(page, PASSWORD, "newsecret456", "newsecret456")
    expect(page.locator("#message")).to_have_text(
        "Password changed. Please log in again with your new password."
    )
    expect(page.locator("#login-link")).to_be_visible()
    assert page.evaluate("localStorage.getItem('token')") is None

    # The old password no longer works
    log_in_with_form(page, user["email"], PASSWORD)
    expect(page.locator("#message")).to_have_text("Invalid email or password")

    # The new password works
    log_in_with_form(page, user["email"], "newsecret456")
    expect(page.locator("#message")).to_have_text(f"Login successful! Welcome, {user['username']}.")


@pytest.mark.e2e
def test_navigate_between_dashboard_and_profile(page, fastapi_server):
    """The links take the user between the dashboard and the profile page."""
    user = new_user()
    log_in_and_open(page, user, "/dashboard")
    page.click("#profile-link")
    expect(page.locator("#current-username")).to_have_text(user["username"])
    page.click("#dashboard-link")
    expect(page).to_have_url(f"{BASE_URL}/dashboard")


# ---------- Profile: negative ----------

@pytest.mark.e2e
@pytest.mark.parametrize("username, email, expected_error", [
    ("ab", "ok@example.com", "Username must be between 3 and 50 characters."),
    ("good_name", "not-an-email", "Please enter a valid email address."),
])
def test_update_profile_invalid(page, fastapi_server, username, email, expected_error):
    """Invalid profile data shows an error and the old details stay."""
    user = new_user()
    open_profile(page, user)
    page.fill("#username", username)
    page.fill("#email", email)
    page.click("#profile-form button[type=submit]")
    expect(page.locator("#message")).to_have_text(expected_error)
    expect(page.locator("#current-username")).to_have_text(user["username"])


@pytest.mark.e2e
def test_update_profile_duplicate_username(page, fastapi_server):
    """Taking another user's username shows the server's error."""
    other = new_user()
    user = new_user()
    open_profile(page, user)
    page.fill("#username", other["username"])
    page.click("#profile-form button[type=submit]")
    expect(page.locator("#message")).to_have_text("Username or email already registered")


@pytest.mark.e2e
@pytest.mark.parametrize("current, new, confirm, expected_error", [
    ("", "newsecret456", "newsecret456", "Please enter your current password."),
    (PASSWORD, "short", "short", "New password must be at least 8 characters."),
    (PASSWORD, "newsecret456", "different789", "New passwords do not match."),
    (PASSWORD, PASSWORD, PASSWORD, "New password must be different from the current password."),
])
def test_change_password_invalid_input(page, fastapi_server, current, new, confirm, expected_error):
    """Client-side checks stop bad password changes before they are sent."""
    user = new_user()
    open_profile(page, user)
    change_password_form(page, current, new, confirm)
    expect(page.locator("#message")).to_have_text(expected_error)
    expect(page.locator("#app")).to_be_visible()  # still logged in


@pytest.mark.e2e
def test_change_password_wrong_current_password(page, fastapi_server):
    """A wrong current password shows the server's error, and the user stays logged in."""
    user = new_user()
    open_profile(page, user)
    change_password_form(page, "wrongpass", "newsecret456", "newsecret456")
    expect(page.locator("#message")).to_have_text("Current password is incorrect")
    expect(page.locator("#app")).to_be_visible()


@pytest.mark.e2e
def test_profile_without_login(page, fastapi_server):
    """Without a token, the profile page asks the user to log in."""
    page.goto(f"{BASE_URL}/profile")
    expect(page.locator("#message")).to_have_text("Please log in to see your profile.")
    expect(page.locator("#app")).to_be_hidden()


@pytest.mark.e2e
def test_profile_with_invalid_token(page, fastapi_server):
    """A bad token gets a 401, and the page logs the user out."""
    page.goto(f"{BASE_URL}/login")
    page.evaluate("localStorage.setItem('token', 'not-a-real-token')")
    page.goto(f"{BASE_URL}/profile")
    expect(page.locator("#message")).to_have_text("Your session has expired. Please log in again.")
    expect(page.locator("#app")).to_be_hidden()


# ---------- Stats on the dashboard ----------

def add_calculation(page, a, operation, b):
    """Fill in and submit the Add form on the dashboard."""
    page.fill("#add-a", a)
    page.select_option("#add-type", operation)
    page.fill("#add-b", b)
    page.click("#add-form button[type=submit]")


@pytest.mark.e2e
def test_stats_start_empty(page, fastapi_server):
    """A new user's stats show zero and no most used type."""
    log_in_and_open(page, new_user(), "/dashboard")
    expect(page.locator("#stat-total")).to_have_text("0")
    expect(page.locator("#stat-most-used")).to_have_text("None yet")


@pytest.mark.e2e
def test_stats_update_after_adding(page, fastapi_server):
    """Stats update as calculations are added and deleted."""
    log_in_and_open(page, new_user(), "/dashboard")
    expect(page.locator("#empty")).to_be_visible()

    add_calculation(page, "2", "Add", "3")        # 5
    expect(page.locator("#stat-total")).to_have_text("1")
    add_calculation(page, "10", "Multiply", "1")  # 10
    expect(page.locator("#stat-total")).to_have_text("2")
    add_calculation(page, "4", "Add", "11")       # 15
    expect(page.locator("#stat-total")).to_have_text("3")
    expect(page.locator("#stat-add")).to_have_text("2")
    expect(page.locator("#stat-multiply")).to_have_text("1")
    expect(page.locator("#stat-average")).to_have_text("10")
    expect(page.locator("#stat-most-used")).to_have_text("Add")

    # Deleting a calculation lowers the total
    page.locator("#calc-rows tr").first.get_by_role("button", name="Delete").click()
    expect(page.locator("#stat-total")).to_have_text("2")