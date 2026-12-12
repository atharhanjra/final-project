"""
User routes: register, login, and profile (view, update, change password).
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    PasswordChange,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserRead,
    UserUpdate,
)
from app.security import create_access_token, decode_access_token
from app.user_service import authenticate_user, change_password, create_user, update_user_profile

router = APIRouter(prefix="/users", tags=["users"])

# Reads the "Authorization: Bearer <token>" header from a request
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Find the logged-in user from their token, or stop with a 401 error."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user_id = decode_access_token(credentials.credentials)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


@router.post("/register", response_model=UserRead, status_code=201)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """Create a new user. The password is hashed before it is saved."""
    try:
        return create_user(db, user_in)
    except IntegrityError:
        # The unique constraint on username or email was broken
        db.rollback()
        raise HTTPException(status_code=400, detail="Username or email already registered")


@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """Check an email and password, and return a JWT if they match."""
    user = authenticate_user(db, credentials.email, credentials.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(
        access_token=create_access_token(user.id),
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: User = Depends(get_current_user)):
    """Return the logged-in user. Requires a valid token."""
    return current_user


@router.put("/me", response_model=UserRead)
def update_current_user(
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the logged-in user's username and email."""
    try:
        return update_user_profile(db, current_user, user_in)
    except IntegrityError:
        # Another user already has this username or email
        db.rollback()
        raise HTTPException(status_code=400, detail="Username or email already registered")


@router.post("/me/password")
def change_current_user_password(
    passwords: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the logged-in user's password. The current password has to be right."""
    # 400 instead of 401 so the page doesn't log the user out for a typo
    changed = change_password(db, current_user, passwords.current_password, passwords.new_password)
    if not changed:
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    return {"message": "Password changed successfully"}