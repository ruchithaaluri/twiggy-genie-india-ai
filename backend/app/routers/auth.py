from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_auth, get_current_user
from app.models.user import User, UserSession
from app.schemas.auth import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserProfileOut,
)
from app.services.auth_service import (
    AuthError,
    create_eval_user_and_token,
    login_user,
    register_user,
    revoke_session,
    update_user_profile,
)

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication"])
eval_router = APIRouter(prefix="/api/eval", tags=["Evaluation"])
profile_router = APIRouter(prefix="/api/profile", tags=["Profile"])


@auth_router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    try:
        user, token = register_user(db, req)
        return AuthResponse(access_token=token, user=UserProfileOut.model_validate(user))
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@auth_router.post("/login", response_model=AuthResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    try:
        user, token = login_user(db, req.email, req.password)
        return AuthResponse(access_token=token, user=UserProfileOut.model_validate(user))
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@auth_router.post("/logout")
def logout(
    auth: tuple[User, UserSession] = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    _, session = auth
    revoke_session(db, session)
    return {"status": "logged_out"}


@auth_router.get("/me", response_model=UserProfileOut)
def me(user: User = Depends(get_current_user)):
    return UserProfileOut.model_validate(user)


@eval_router.post("/token", response_model=EvalTokenResponse)
def issue_eval_token(req: EvalTokenRequest, db: Session = Depends(get_db)):
    """
    Competition evaluation endpoint: creates a fresh isolated user matching the
    requested diet, allergens, city, and budget, and returns a Bearer token
    usable across both the REST API and /mcp Streamable HTTP server.
    """
    _, token = create_eval_user_and_token(db, req)
    return EvalTokenResponse(token=token)


@profile_router.get("", response_model=UserProfileOut)
def get_profile(user: User = Depends(get_current_user)):
    return UserProfileOut.model_validate(user)


@profile_router.put("", response_model=UserProfileOut)
@profile_router.patch("", response_model=UserProfileOut)
def update_profile(
    req: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = update_user_profile(db, user, req)
    return UserProfileOut.model_validate(updated)
