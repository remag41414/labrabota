from inetshop.lr4.models import Order
from .base import BaseRepository

class OrderRepository(BaseRepository):
    def create(self, customer_id: int, total_amount: float, payment_method: str,
               delivery_method: str, delivery_address: str, status: str = "Новый", conn=None) -> Order:
        def op(db):
            cur = db.execute(
                "INSERT INTO orders(customer_id, status, total_amount, payment_method, delivery_method, delivery_address) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (customer_id, status, total_amount, payment_method, delivery_method, delivery_address),
            )
            return Order.from_row(db.execute(
                "SELECT * FROM orders WHERE order_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, order_id: int, conn=None) -> Order | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone()), conn)

    def get_all(self, conn=None) -> list[Order]:
        return self._run(lambda db: [Order.from_row(r) for r in db.execute(
            "SELECT * FROM orders ORDER BY created_at DESC, order_id DESC"
        ).fetchall()], conn)

    def get_by_customer(self, customer_id: int, conn=None) -> list[Order]:
        return self._run(lambda db: [Order.from_row(r) for r in db.execute(
            "SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC, order_id DESC",
            (customer_id,),
        ).fetchall()], conn)

    def update(self, order_id: int, *, status: str, total_amount: float,
               payment_method: str, delivery_method: str, delivery_address: str,
               conn=None) -> Order | None:
        def op(db):
            cur = db.execute(
                "UPDATE orders SET status = ?, total_amount = ?, payment_method = ?, "
                "delivery_method = ?, delivery_address = ? WHERE order_id = ?",
                (status, total_amount, payment_method, delivery_method, delivery_address, order_id),
            )
            if not cur.rowcount:
                return None
            return Order.from_row(db.execute(
                "SELECT * FROM orders WHERE order_id = ?", (order_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, order_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM orders WHERE order_id = ?", (order_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return Order.from_row(row) if row else None
