import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.user import User, UserSession
from app.schemas.auth import EvalTokenRequest, ProfileUpdateRequest, RegisterRequest
from app.services.eta_service import get_user_coordinates

password_hasher = PasswordHash.recommended()


class AuthError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def _create_access_token(user: User, db: Session) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    jti = uuid.uuid4().hex

    db.add(
        UserSession(
            jti=jti,
            user_id=user.id,
            expires_at=expires_at,
        )
    )
    db.flush()

    payload = {
        "sub": user.id,
        "jti": jti,
        "diet": user.diet,
        "city": user.city,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def register_user(db: Session, req: RegisterRequest) -> tuple[User, str]:
    existing = db.scalar(select(User).where(User.email == req.email.lower()))
    if existing is not None:
        raise AuthError(409, "An account with this email already exists.")

    lat, lng = get_user_coordinates(req.city)
    user = User(
        email=req.email.lower(),
        name=req.name.strip(),
        password_hash=hash_password(req.password),
        delivery_address=req.delivery_address.strip(),
        city=req.city.strip(),
        lat=lat,
        lng=lng,
        diet=req.diet,
        allergens=req.allergens,
        default_budget=req.default_budget,
        remember_preferences=req.remember_preferences,
        is_eval_user=False,
    )
    db.add(user)
    db.flush()
    token = _create_access_token(user, db)
    db.commit()
    db.refresh(user)
    return user, token


def login_user(db: Session, email: str, password: str) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError(401, "Invalid email or password.")

    token = _create_access_token(user, db)
    db.commit()
    db.refresh(user)
    return user, token


def create_eval_user_and_token(db: Session, req: EvalTokenRequest) -> tuple[User, str]:
    lat, lng = get_user_coordinates(req.city)
    user = User(
        email=None,
        name=req.name or f"Eval User ({req.city})",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        delivery_address=req.delivery_address or f"City Center, {req.city}",
        city=req.city.strip(),
        lat=lat,
        lng=lng,
        diet=req.diet,
        allergens=req.allergens,
        default_budget=req.budget,
        remember_preferences=False,
        is_eval_user=True,
    )
    db.add(user)
    db.flush()
    token = _create_access_token(user, db)
    db.commit()
    db.refresh(user)
    return user, token


def decode_and_verify_token(db: Session, token: str) -> tuple[User, UserSession]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise AuthError(401, "Authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError(401, "Invalid authentication token.") from exc

    user_id = payload.get("sub")
    jti = payload.get("jti")
    if not user_id or not jti:
        raise AuthError(401, "Malformed authentication token.")

    session = db.get(UserSession, jti)
    if session is None or session.user_id != user_id:
        raise AuthError(401, "Session not found.")
    if session.revoked_at is not None:
        raise AuthError(401, "Session has been logged out.")

    now = datetime.now(timezone.utc)
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise AuthError(401, "Session has expired.")

    user = db.get(User, user_id)
    if user is None:
        raise AuthError(401, "Authenticated user does not exist.")
    return user, session


def revoke_session(db: Session, session: UserSession) -> None:
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()


def update_user_profile(db: Session, user: User, req: ProfileUpdateRequest) -> User:
    if req.name is not None:
        user.name = req.name.strip()
    if req.delivery_address is not None:
        user.delivery_address = req.delivery_address.strip()
    if req.city is not None:
        user.city = req.city.strip()
        if req.lat is None and req.lng is None:
            user.lat, user.lng = get_user_coordinates(user.city)
    if req.lat is not None and req.lng is not None:
        user.lat = req.lat
        user.lng = req.lng
    if req.diet is not None:
        user.diet = req.diet
    if req.allergens is not None:
        user.allergens = req.allergens
    if req.clear_budget:
        user.default_budget = None
    elif req.default_budget is not None:
        user.default_budget = req.default_budget
    if req.remember_preferences is not None:
        user.remember_preferences = req.remember_preferences

    db.commit()
    db.refresh(user)
    return user


def hash_token_for_log(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:12]
