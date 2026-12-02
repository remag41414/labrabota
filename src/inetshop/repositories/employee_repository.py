from inetshop.lr4.models import Employee
from .base import BaseRepository

class EmployeeRepository(BaseRepository):
    def create(self, user_id: int, full_name: str, position: str,
               is_active: int = 1, conn=None) -> Employee:
        def op(db):
            cur = db.execute(
                "INSERT INTO employees(user_id, full_name, position, is_active) VALUES (?, ?, ?, ?)",
                (user_id, full_name, position, is_active),
            )
            return Employee.from_row(db.execute(
                "SELECT * FROM employees WHERE employee_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, employee_id: int, conn=None) -> Employee | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM employees WHERE employee_id = ?", (employee_id,)
        ).fetchone()), conn)

    def get_by_user_id(self, user_id: int, conn=None) -> Employee | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM employees WHERE user_id = ?", (user_id,)
        ).fetchone()), conn)

    def get_all(self, conn=None) -> list[Employee]:
        return self._run(lambda db: [Employee.from_row(r) for r in db.execute(
            "SELECT * FROM employees ORDER BY employee_id"
        ).fetchall()], conn)

    def update(self, employee_id: int, *, full_name: str, position: str,
               is_active: int, conn=None) -> Employee | None:
        def op(db):
            cur = db.execute(
                "UPDATE employees SET full_name = ?, position = ?, is_active = ? WHERE employee_id = ?",
                (full_name, position, is_active, employee_id),
            )
            if not cur.rowcount:
                return None
            return Employee.from_row(db.execute(
                "SELECT * FROM employees WHERE employee_id = ?", (employee_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, employee_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM employees WHERE employee_id = ?", (employee_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return Employee.from_row(row) if row else None
