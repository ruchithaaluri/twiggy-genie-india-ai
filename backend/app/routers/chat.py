import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import database
from app.agent.genie import GenieAgent
from app.deps import get_current_auth
from app.models.chat import ChatSession
from app.models.user import User, UserSession
from app.schemas.chat import ChatRequest, ChatSessionOut

router = APIRouter(prefix="/api/chat", tags=["Genie Chat"])


def _extract_bearer_token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    tok = request.query_params.get("token")
    if tok:
        return tok
    raise HTTPException(status_code=401, detail="Missing Bearer token.")


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    auth: tuple[User, UserSession] = Depends(get_current_auth),
    db: Session = Depends(database.get_db),
):
    user, _ = auth
    sessions = db.scalars(
        select(ChatSession)
        .options(selectinload(ChatSession.messages))
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
        .limit(20)
    ).all()
    return [ChatSessionOut.model_validate(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=ChatSessionOut)
def get_session(
    session_id: str,
    auth: tuple[User, UserSession] = Depends(get_current_auth),
    db: Session = Depends(database.get_db),
):
    user, _ = auth
    sess = db.scalar(
        select(ChatSession)
        .options(selectinload(ChatSession.messages))
        .where(ChatSession.id == session_id, ChatSession.user_id == user.id)
    )
    if sess is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return ChatSessionOut.model_validate(sess)


@router.post("/message")
async def send_message_sync(
    req: ChatRequest,
    request: Request,
    auth: tuple[User, UserSession] = Depends(get_current_auth),
    db: Session = Depends(database.get_db),
):
    user, _ = auth
    token = _extract_bearer_token(request)
    # Detect if running in TestClient (ASGI) vs live HTTP server
    asgi_app = request.app if request.url.hostname in ("testserver", "testclient") else None
    agent = GenieAgent(bearer_token=token, asgi_app=asgi_app)
    return await agent.handle_message(db, user, req.message, session_id=req.session_id)


@router.post("/stream")
async def stream_message(
    req: ChatRequest,
    request: Request,
    auth: tuple[User, UserSession] = Depends(get_current_auth),
):
    user, _ = auth
    token = _extract_bearer_token(request)
    asgi_app = request.app if request.url.hostname in ("testserver", "testclient") else None

    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def emit(event: dict) -> None:
        await queue.put(event)

    async def run_agent() -> None:
        db = database.SessionLocal()
        try:
            db_user = db.get(User, user.id)
            agent = GenieAgent(bearer_token=token, asgi_app=asgi_app)
            await agent.handle_message(db, db_user, req.message, session_id=req.session_id, emit=emit)
        except Exception as exc:
            await queue.put({"type": "error", "message": str(exc)})
        finally:
            db.close()
            await queue.put(None)

    async def event_stream():
        task = asyncio.create_task(run_agent())
        try:
            while True:
                ev = await queue.get()
                if ev is None:
                    break
                ev_type = ev.get("type", "message")
                yield f"event: {ev_type}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
        finally:
            await task

    return StreamingResponse(event_stream(), media_type="text/event-stream")
