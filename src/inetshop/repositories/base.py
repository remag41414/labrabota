from __future__ import annotations

from typing import Callable, TypeVar
import sqlite3

from inetshop.lr4.database import get_connection

T = TypeVar("T")

class BaseRepository:
    """Общая обвязка подключения. SQL остаётся только в конкретных репозиториях."""

    @staticmethod
    def _run(operation: Callable[[sqlite3.Connection], T], conn=None) -> T:
        if conn is not None:
            return operation(conn)
        with get_connection() as connection:
            return operation(connection)

    @staticmethod
    def _exists(conn: sqlite3.Connection, table: str, id_column: str, value: int) -> bool:
        # table/id_column задаются только самим кодом репозитория, не пользовательским вводом.
        row = conn.execute(
            f"SELECT 1 FROM {table} WHERE {id_column} = ? LIMIT 1", (value,)
        ).fetchone()
        return row is not None
