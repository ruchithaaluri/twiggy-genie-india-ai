from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserSession
from app.services.auth_service import AuthError, decode_and_verify_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    token: str | None = None
    if credentials and credentials.scheme.lower() == "bearer":
        token = credentials.credentials
    elif request.query_params.get("token"):
        # Allowed specifically for browser EventSource SSE connections where headers cannot be customized
        token = request.query_params.get("token")

    if not token:
        raise HTTPException(status_code=401, detail="Missing Bearer authentication token.")

    try:
        return decode_and_verify_token(db, token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def get_current_user(auth: tuple[User, UserSession] = Depends(get_current_auth)) -> User:
    return auth[0]
