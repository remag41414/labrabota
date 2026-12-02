from inetshop.lr4.models import Customer
from .base import BaseRepository

class CustomerRepository(BaseRepository):
    def create(self, user_id: int, full_name: str, phone: str, email: str,
               delivery_address: str, conn=None) -> Customer:
        def op(db):
            cur = db.execute(
                "INSERT INTO customers(user_id, full_name, phone, email, delivery_address) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, full_name, phone, email, delivery_address),
            )
            return Customer.from_row(db.execute(
                "SELECT * FROM customers WHERE customer_id = ?", (cur.lastrowid,)
            ).fetchone())
        return self._run(op, conn)

    def get_by_id(self, customer_id: int, conn=None) -> Customer | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM customers WHERE customer_id = ?", (customer_id,)
        ).fetchone()), conn)

    def get_by_user_id(self, user_id: int, conn=None) -> Customer | None:
        return self._run(lambda db: self._map(db.execute(
            "SELECT * FROM customers WHERE user_id = ?", (user_id,)
        ).fetchone()), conn)

    def get_all(self, conn=None) -> list[Customer]:
        return self._run(lambda db: [Customer.from_row(r) for r in db.execute(
            "SELECT * FROM customers ORDER BY customer_id"
        ).fetchall()], conn)

    def update(self, customer_id: int, *, full_name: str, phone: str, email: str,
               delivery_address: str, conn=None) -> Customer | None:
        def op(db):
            cur = db.execute(
                "UPDATE customers SET full_name = ?, phone = ?, email = ?, delivery_address = ? "
                "WHERE customer_id = ?",
                (full_name, phone, email, delivery_address, customer_id),
            )
            if not cur.rowcount:
                return None
            return Customer.from_row(db.execute(
                "SELECT * FROM customers WHERE customer_id = ?", (customer_id,)
            ).fetchone())
        return self._run(op, conn)

    def delete(self, customer_id: int, conn=None) -> bool:
        return self._run(lambda db: db.execute(
            "DELETE FROM customers WHERE customer_id = ?", (customer_id,)
        ).rowcount > 0, conn)

    @staticmethod
    def _map(row):
        return Customer.from_row(row) if row else None
