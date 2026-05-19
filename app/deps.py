from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import unauthorized
from app.core.security import TokenError, decode_access_token
from app.db.models.user import User
from app.db.session import SessionLocal


bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized("Missing bearer token")

    try:
        payload = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise unauthorized(f"Invalid token: {exc}")

    sub = payload.get("sub")
    if not sub:
        raise unauthorized("Token missing subject")

    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        raise unauthorized("Token subject not an int")

    user = db.get(User, user_id)
    if user is None:
        raise unauthorized("User not found")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
