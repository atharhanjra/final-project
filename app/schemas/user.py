"""
Pydantic schemas for user data.

UserCreate checks the data sent to create a user before it reaches the
database. UserRead is what the app sends back, and it never includes the
password or its hash.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class UserCreate(BaseModel):
    """Data needed to create a new user."""

    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    # bcrypt only uses the first 72 bytes of a password, so longer ones are rejected
    password: str = Field(min_length=8, max_length=72)


class UserRead(BaseModel):
    """User details that are safe to return (no password or password hash)."""

    # Lets Pydantic read the values straight from a SQLAlchemy User object
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    created_at: datetime

class UserLogin(BaseModel):
    """Data needed to log in."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """What a successful login returns: the JWT and the user's details."""

    access_token: str
    token_type: str = "bearer"
    user: UserRead

class UserUpdate(BaseModel):
    """What a logged-in user sends to change their profile."""

    username: str = Field(min_length=3, max_length=50)
    email: EmailStr


class PasswordChange(BaseModel):
    """What a logged-in user sends to change their password."""

    current_password: str
    new_password: str = Field(min_length=8, max_length=72)

    @model_validator(mode="after")
    def check_new_password_is_different(self):
        """Don't allow the new password to be the same as the old one."""
        if self.new_password == self.current_password:
            raise ValueError("New password must be different from the current password")
        return self