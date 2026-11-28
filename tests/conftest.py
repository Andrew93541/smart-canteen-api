"""Shared pytest fixtures with isolated JSON storage."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import create_app
from app.storage.json_store import JsonStore


@pytest.fixture
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point CANTEEN_DATA_DIR at an isolated temporary directory per test."""
    data_dir = tmp_path / "data"
    monkeypatch.setenv("CANTEEN_DATA_DIR", str(data_dir))
    return data_dir


@pytest.fixture
def store(isolated_data_dir: Path) -> JsonStore:
    """Provide an initialized JsonStore backed by isolated_data_dir."""
    json_store = JsonStore(isolated_data_dir)
    json_store.initialize()
    return json_store


@pytest.fixture
def client(isolated_data_dir: Path) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient running lifespan against isolated_data_dir."""
    application = create_app()
    with TestClient(application) as test_client:
        yield test_client
