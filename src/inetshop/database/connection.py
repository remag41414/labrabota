"""Подключение и инициализация SQLite для проекта inetshop."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


# database/connection.py -> inetshop -> src -> корень репозитория
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "orders.db"
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_db_path() -> Path:
    """Возвращает путь к БД. Переменная INETSHOP_DB_PATH полезна для тестов."""
    configured = os.getenv("INETSHOP_DB_PATH")
    return Path(configured).expanduser().resolve() if configured else DEFAULT_DB_PATH


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Открывает соединение, включает FK и автоматически делает commit/rollback."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database() -> Path:
    """Создаёт недостающие таблицы и мягко обновляет БД из предыдущей ЛР-3."""
    with get_connection() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        user_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        # В предыдущей версии users мог не содержать поле для хеша пароля.
        if "password_hash" not in user_columns:
            conn.execute(
                "ALTER TABLE users ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''"
            )
        conn.execute("PRAGMA user_version = 2")
    return get_db_path()
