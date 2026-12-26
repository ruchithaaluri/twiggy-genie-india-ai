import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database
from app.config import get_settings
from app.models import *  # noqa: F401, F403
from app.services.dataset_importer import import_dataset


@pytest.fixture()
def test_db_url(tmp_path: Path) -> str:
    db_path = tmp_path / "test_twiggy.db"
    return f"sqlite:///{db_path.as_posix()}"


@pytest.fixture()
def app_client(test_db_url: str, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    monkeypatch.setenv("ORDER_SIMULATOR_STEP_SECONDS", "0")
    monkeypatch.setenv("ENFORCE_OPERATING_HOURS", "false")
    # Protect free-tier API quota: deterministic tests never hit external LLMs unless overridden in test
    monkeypatch.setenv("LLM_PROVIDER", "local_structured")
    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()

    database.configure_database(test_db_url)
    database.Base.metadata.create_all(bind=database.engine)

    db = database.SessionLocal()
    try:
        import_dataset(db)
    finally:
        db.close()

    from app.main import create_app

    app = create_app(start_background_tasks=False)
    with TestClient(app) as client:
        yield client

    database.engine.dispose()
    get_settings.cache_clear()
