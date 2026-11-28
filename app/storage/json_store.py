"""JSON file-based storage layer with safe initialization and atomic writes.

Concurrency Note:
JsonStore shares a per-directory threading.RLock across instances within a single
Python process and replaces files atomically via temporary file + fsync + os.replace.
It is NOT multi-process ACID transaction-safe (run Uvicorn as a single worker).
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"

_REGISTRY_LOCK = threading.Lock()
_DIR_LOCKS: dict[Path, threading.RLock] = {}


def _get_dir_lock(data_dir: Path) -> threading.RLock:
    """Return a shared re-entrant lock for a resolved data directory path."""
    resolved = data_dir.resolve()
    with _REGISTRY_LOCK:
        lock = _DIR_LOCKS.get(resolved)
        if lock is None:
            lock = threading.RLock()
            _DIR_LOCKS[resolved] = lock
        return lock


class StorageError(Exception):
    """Base exception for JSON storage failures."""


class StorageCorruptionError(StorageError):
    """Raised when a JSON data file contains invalid JSON or an invalid root type."""


class JsonStore:
    """Manages menu.json and orders.json without overwriting existing or corrupt data."""

    MENU_FILENAME = "menu.json"
    ORDERS_FILENAME = "orders.json"

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.menu_file = self.data_dir / self.MENU_FILENAME
        self.orders_file = self.data_dir / self.ORDERS_FILENAME
        # shortcut: in-process lock only, add fcntl file locking if running multi-worker uvicorn
        self._lock = _get_dir_lock(self.data_dir)

    @property
    def lock(self) -> threading.RLock:
        """Shared re-entrant lock guarding read-modify-write sequences on this data_dir."""
        return self._lock

    def initialize(self) -> None:
        """Ensure data directory and JSON files exist, validating any existing files."""
        with self._lock:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            for file_path in (self.menu_file, self.orders_file):
                if not file_path.exists():
                    self._atomic_write(file_path, [])
                else:
                    self._read_and_validate(file_path)

    def read_menu(self) -> list[dict[str, Any]]:
        """Read and validate all records from menu.json."""
        return self.read_records(self.menu_file)

    def write_menu(self, records: list[dict[str, Any]]) -> None:
        """Atomically persist all records to menu.json."""
        self.write_records(self.menu_file, records)

    def read_orders(self) -> list[dict[str, Any]]:
        """Read and validate all records from orders.json."""
        return self.read_records(self.orders_file)

    def write_orders(self, records: list[dict[str, Any]]) -> None:
        """Atomically persist all records to orders.json."""
        self.write_records(self.orders_file, records)

    def read_records(self, file_path: Path) -> list[dict[str, Any]]:
        """Read a JSON list of object records from disk, creating [] if missing."""
        with self._lock:
            if not file_path.exists():
                self.data_dir.mkdir(parents=True, exist_ok=True)
                self._atomic_write(file_path, [])
                return []
            return self._read_and_validate(file_path)

    def write_records(self, file_path: Path, records: list[dict[str, Any]]) -> None:
        """Validate record structure in memory and write atomically to disk."""
        if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
            raise ValueError("Records payload must be a list of dictionaries.")
        with self._lock:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            if file_path.exists():
                # Never overwrite a corrupted file silently; verify readability first.
                self._read_and_validate(file_path)
            self._atomic_write(file_path, records)

    def _read_and_validate(self, file_path: Path) -> list[dict[str, Any]]:
        try:
            raw_text = file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Unable to read storage file '{file_path}': {exc}") from exc

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise StorageCorruptionError(
                f"Invalid JSON in '{file_path.name}' at line {exc.lineno}, column {exc.colno}: {exc.msg}"
            ) from exc

        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            raise StorageCorruptionError(
                f"Invalid structure in '{file_path.name}': root must be a JSON array of objects."
            )

        return data

    def _atomic_write(self, file_path: Path, records: list[dict[str, Any]]) -> None:
        serialized = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=file_path.parent,
                prefix=f".{file_path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(serialized)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, file_path)
        except Exception as exc:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            if isinstance(exc, StorageError):
                raise
            raise StorageError(f"Failed to write storage file '{file_path}': {exc}") from exc


def get_data_dir() -> Path:
    """Resolve the active JSON storage directory from environment or project default."""
    configured = os.getenv("CANTEEN_DATA_DIR")
    return Path(configured).expanduser().resolve() if configured else DEFAULT_DATA_DIR


def get_json_store() -> JsonStore:
    """FastAPI dependency provider for JsonStore."""
    return JsonStore(get_data_dir())
