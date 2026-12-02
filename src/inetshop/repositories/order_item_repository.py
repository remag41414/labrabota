from inetshop.lr4.models import OrderItem
from .base import BaseRepository

class OrderItemRepository(BaseRepository):
    def create(self, order_id: int, product_id: int, quantity: int,
               unit_price: float, conn=None) -> OrderItem:
        def op(db):
            cur = db.execute(
                "INSERT INTO order_items(order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                (order_id, product_id, quantity, unit_price),
            )
            return OrderItem.from_row(db.execute(
                "SELECT * FROM order_items WHERE order_item_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, order_item_id: int, conn=None) -> OrderItem | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM order_items WHERE order_item_id = ?", (order_item_id,)
        ).fetchone()), conn)

    def get_by_order(self, order_id: int, conn=None) -> list[OrderItem]:
        return self._run(lambda db: [OrderItem.from_row(r) for r in db.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY order_item_id", (order_id,)
        ).fetchall()], conn)

    def get_all(self, conn=None) -> list[OrderItem]:
        return self._run(lambda db: [OrderItem.from_row(r) for r in db.execute(
            "SELECT * FROM order_items ORDER BY order_item_id"
        ).fetchall()], conn)

    def update(self, order_item_id: int, *, quantity: int, unit_price: float, conn=None) -> OrderItem | None:
        def op(db):
            cur = db.execute(
                "UPDATE order_items SET quantity = ?, unit_price = ? WHERE order_item_id = ?",
                (quantity, unit_price, order_item_id),
            )
            if not cur.rowcount:
                return None
            return OrderItem.from_row(db.execute(
                "SELECT * FROM order_items WHERE order_item_id = ?", (order_item_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, order_item_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM order_items WHERE order_item_id = ?", (order_item_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return OrderItem.from_row(row) if row else None
