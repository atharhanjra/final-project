"""
Unit tests for the profile schemas, profile/password functions, and stats.
MagicMock is used as a fake database so no real database is needed.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.calculation_service import summarize_calculations
from app.schemas.user import PasswordChange, UserUpdate
from app.security import hash_password, verify_password
from app.user_service import change_password, update_user_profile


# ---------- UserUpdate schema ----------

def test_user_update_valid():
    """A valid username and email are accepted."""
    data = UserUpdate(username="alice2", email="alice2@example.com")
    assert data.username == "alice2"
    assert data.email == "alice2@example.com"


@pytest.mark.parametrize("username, email", [
    ("ab", "alice@example.com"),        # username too short
    ("a" * 51, "alice@example.com"),    # username too long
    ("alice", "not-an-email"),          # bad email
    ("alice", ""),                      # empty email
])
def test_user_update_invalid(username, email):
    """Bad usernames or emails are rejected."""
    with pytest.raises(ValidationError):
        UserUpdate(username=username, email=email)


# ---------- PasswordChange schema ----------

def test_password_change_valid():
    """A new password that is long enough and different is accepted."""
    data = PasswordChange(current_password="oldpass123", new_password="newpass123")
    assert data.new_password == "newpass123"


def test_password_change_too_short():
    """A new password under 8 characters is rejected."""
    with pytest.raises(ValidationError):
        PasswordChange(current_password="oldpass123", new_password="short")


def test_password_change_too_long():
    """A new password over 72 characters (bcrypt's limit) is rejected."""
    with pytest.raises(ValidationError):
        PasswordChange(current_password="oldpass123", new_password="a" * 73)


def test_password_change_same_as_current():
    """The new password can't be the same as the current one."""
    with pytest.raises(ValidationError, match="must be different"):
        PasswordChange(current_password="samepass123", new_password="samepass123")


# ---------- update_user_profile ----------

def test_update_user_profile_saves_new_values():
    """The new username and email are set, then saved to the database."""
    db = MagicMock()
    user = SimpleNamespace(username="alice", email="alice@example.com")

    result = update_user_profile(db, user, UserUpdate(username="alice2", email="new@example.com"))

    assert result.username == "alice2"
    assert result.email == "new@example.com"
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


# ---------- change_password ----------

def test_change_password_with_correct_current_password():
    """With the right current password, a new hash is saved."""
    db = MagicMock()
    user = SimpleNamespace(password_hash=hash_password("oldpass123"))

    assert change_password(db, user, "oldpass123", "newpass123") is True
    assert verify_password("newpass123", user.password_hash)
    assert not verify_password("oldpass123", user.password_hash)
    assert user.password_hash != "newpass123"  # stored as a hash, not plain text
    db.commit.assert_called_once()


def test_change_password_with_wrong_current_password():
    """With the wrong current password, nothing changes."""
    db = MagicMock()
    old_hash = hash_password("oldpass123")
    user = SimpleNamespace(password_hash=old_hash)

    assert change_password(db, user, "wrongpass", "newpass123") is False
    assert user.password_hash == old_hash
    db.commit.assert_not_called()


# ---------- summarize_calculations (stats) ----------

def calc(calc_type, result):
    """Make a simple fake calculation."""
    return SimpleNamespace(type=calc_type, result=result)


def test_summarize_no_calculations():
    """With no calculations, everything is zero or None."""
    stats = summarize_calculations([])
    assert stats["total"] == 0
    assert stats["by_type"] == {"Add": 0, "Sub": 0, "Multiply": 0, "Divide": 0}
    assert stats["average_result"] is None
    assert stats["most_used"] is None


def test_summarize_counts_and_average():
    """Counts each type, finds the most used, and averages the results."""
    calculations = [calc("Add", 5), calc("Add", 10), calc("Divide", 2.5), calc("Multiply", 20)]
    stats = summarize_calculations(calculations)
    assert stats["total"] == 4
    assert stats["by_type"] == {"Add": 2, "Sub": 0, "Multiply": 1, "Divide": 1}
    assert stats["average_result"] == 9.38  # (5 + 10 + 2.5 + 20) / 4 = 9.375
    assert stats["most_used"] == "Add"


def test_summarize_tie_picks_first_type():
    """If two types are tied, the first one in the list (Add, Sub, ...) wins."""
    stats = summarize_calculations([calc("Sub", 1), calc("Add", 3)])
    assert stats["most_used"] == "Add"
    assert stats["average_result"] == 2