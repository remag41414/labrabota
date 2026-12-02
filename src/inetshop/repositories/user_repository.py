from inetshop.lr4.models import User
from .base import BaseRepository

class UserRepository(BaseRepository):
    def create(self, login: str, role: str, password_hash: str, conn=None) -> User:
        def op(db):
            cur = db.execute(
                "INSERT INTO users(login, role, password_hash) VALUES (?, ?, ?)",
                (login, role, password_hash),
            )
            return User.from_row(db.execute(
                "SELECT * FROM users WHERE user_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, user_id: int, conn=None) -> User | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()), conn)

    def get_by_login(self, login: str, conn=None) -> User | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM users WHERE login = ? COLLATE NOCASE", (login,)
        ).fetchone()), conn)

    def get_all(self, conn=None) -> list[User]:
        return self._run(lambda db: [User.from_row(r) for r in db.execute(
            "SELECT * FROM users ORDER BY user_id"
        ).fetchall()], conn)

    def update(self, user_id: int, *, login: str, role: str, password_hash: str, conn=None) -> User | None:
        def op(db):
            cur = db.execute(
                "UPDATE users SET login = ?, role = ?, password_hash = ? WHERE user_id = ?",
                (login, role, password_hash, user_id),
            )
            if not cur.rowcount:
                return None
            return User.from_row(db.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, user_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM users WHERE user_id = ?", (user_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return User.from_row(row) if row else None
