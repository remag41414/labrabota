from inetshop.lr4.models import OrderStatusHistory
from .base import BaseRepository

class OrderStatusHistoryRepository(BaseRepository):
    def create(self, order_id: int, old_status: str | None, new_status: str,
               employee_id: int | None = None, comment: str | None = None, conn=None) -> OrderStatusHistory:
        def op(db):
            cur = db.execute(
                "INSERT INTO order_status_history(order_id, old_status, new_status, employee_id, comment) "
                "VALUES (?, ?, ?, ?, ?)",
                (order_id, old_status, new_status, employee_id, comment),
            )
            return OrderStatusHistory.from_row(db.execute(
                "SELECT * FROM order_status_history WHERE history_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, history_id: int, conn=None) -> OrderStatusHistory | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM order_status_history WHERE history_id = ?", (history_id,)
        ).fetchone()), conn)

    def get_by_order(self, order_id: int, conn=None) -> list[OrderStatusHistory]:
        return self._run(lambda db: [OrderStatusHistory.from_row(r) for r in db.execute(
            "SELECT * FROM order_status_history WHERE order_id = ? ORDER BY changed_at, history_id",
            (order_id,),
        ).fetchall()], conn)

    def get_all(self, conn=None) -> list[OrderStatusHistory]:
        return self._run(lambda db: [OrderStatusHistory.from_row(r) for r in db.execute(
            "SELECT * FROM order_status_history ORDER BY changed_at DESC, history_id DESC"
        ).fetchall()], conn)

    def update(self, history_id: int, *, old_status: str | None, new_status: str,
               employee_id: int | None, comment: str | None, conn=None) -> OrderStatusHistory | None:
        def op(db):
            cur = db.execute(
                "UPDATE order_status_history SET old_status = ?, new_status = ?, employee_id = ?, comment = ? "
                "WHERE history_id = ?",
                (old_status, new_status, employee_id, comment, history_id),
            )
            if not cur.rowcount:
                return None
            return OrderStatusHistory.from_row(db.execute(
                "SELECT * FROM order_status_history WHERE history_id = ?", (history_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, history_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM order_status_history WHERE history_id = ?", (history_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return OrderStatusHistory.from_row(row) if row else None
