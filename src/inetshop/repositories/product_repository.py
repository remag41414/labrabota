from inetshop.lr4.models import Product
from .base import BaseRepository

class ProductRepository(BaseRepository):
    def create(self, name: str, description: str | None, price: float,
               stock_quantity: int, is_active: int = 1, conn=None) -> Product:
        def op(db):
            cur = db.execute(
                "INSERT INTO products(name, description, price, stock_quantity, is_active) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, description, price, stock_quantity, is_active),
            )
            return Product.from_row(db.execute(
                "SELECT * FROM products WHERE product_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, product_id: int, conn=None) -> Product | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM products WHERE product_id = ?", (product_id,)
        ).fetchone()), conn)

    def get_all(self, include_inactive: bool = True, conn=None) -> list[Product]:
        def op(db):
            sql = "SELECT * FROM products"
            if not include_inactive:
                sql += " WHERE is_active = 1"
            sql += " ORDER BY product_id"
            return [Product.from_row(r) for r in db.execute(sql).fetchall()]
        return self._run(op, conn)

    def update(self, product_id: int, *, name: str, description: str | None,
               price: float, stock_quantity: int, is_active: int, conn=None) -> Product | None:
        def op(db):
            cur = db.execute(
                "UPDATE products SET name = ?, description = ?, price = ?, "
                "stock_quantity = ?, is_active = ? WHERE product_id = ?",
                (name, description, price, stock_quantity, is_active, product_id),
            )
            if not cur.rowcount:
                return None
            return Product.from_row(db.execute(
                "SELECT * FROM products WHERE product_id = ?", (product_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, product_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM products WHERE product_id = ?", (product_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return Product.from_row(row) if row else None
