"""
Functions for saving and checking users in the database.
"""

from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.security import hash_password, verify_password


def create_user(db: Session, user_in: UserCreate) -> User:
    """
    Save a new user, storing only the hashed password.

    Raises sqlalchemy.exc.IntegrityError if the username or email is already taken.
    """
    user = User(
        username=user_in.username,
        email=user_in.email,
        password_hash=hash_password(user_in.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username_or_email: str, password: str):
    """Return the user if the username (or email) and password match, otherwise None."""
    user = (
        db.query(User)
        .filter((User.username == username_or_email) | (User.email == username_or_email))
        .first()
    )
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user

def update_user_profile(db: Session, user: User, user_in: UserUpdate) -> User:
    """Save a new username and email for the user."""
    user.username = user_in.username
    user.email = user_in.email
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> bool:
    """
    Change the user's password.

    Returns False (and changes nothing) if the current password is wrong.
    The new password is hashed before it is saved, like at registration.
    """
    if not verify_password(current_password, user.password_hash):
        return False
    user.password_hash = hash_password(new_password)
    db.commit()
    return True