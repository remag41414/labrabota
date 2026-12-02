from __future__ import annotations

from collections import defaultdict
import math

from inetshop.database import get_connection
from inetshop.repositories import (
    CustomerRepository, ProductRepository, OrderRepository, OrderItemRepository,
    OrderStatusHistoryRepository, EmployeeRepository,
)
from .errors import ValidationError, NotFoundError, PermissionDeniedError, ConflictError

STATUSES = ("Новый", "В обработке", "Оплачен", "Собран", "Отгружен", "Доставлен", "Отменён")
ALLOWED_TRANSITIONS = {
    "Новый": {"В обработке", "Отменён"},
    "В обработке": {"Оплачен", "Отменён"},
    "Оплачен": {"Собран", "Отменён"},
    "Собран": {"Отгружен"},
    "Отгружен": {"Доставлен"},
    "Доставлен": set(),
    "Отменён": set(),
}

class OrderService:
    def __init__(self):
        self.customers = CustomerRepository()
        self.products = ProductRepository()
        self.orders = OrderRepository()
        self.items = OrderItemRepository()
        self.history = OrderStatusHistoryRepository()
        self.employees = EmployeeRepository()

    def place_order(self, customer_id: int, items: list[tuple[int, int]],
                    payment_method: str, delivery_method: str,
                    delivery_address: str | None = None):
        if not items:
            raise ValidationError("Заказ должен содержать хотя бы одну позицию")
        if not payment_method or not payment_method.strip():
            raise ValidationError("Укажите способ оплаты")
        if not delivery_method or not delivery_method.strip():
            raise ValidationError("Укажите способ доставки")
        quantities: dict[int, int] = defaultdict(int)
        for product_id, quantity in items:
            if (
                isinstance(product_id, bool)
                or not isinstance(product_id, int)
                or product_id <= 0
            ):
                raise ValidationError("ID товара должен быть положительным целым числом")
            if (
                isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity <= 0
            ):
                raise ValidationError(
                    "Количество каждого товара должно быть положительным целым числом"
                )
            quantities[product_id] += quantity

        with get_connection() as conn:
            customer = self.customers.get_by_id(customer_id, conn)
            if not customer:
                raise NotFoundError("Клиент не найден")
            address = (delivery_address or customer.delivery_address).strip()
            if not address:
                raise ValidationError("Не указан адрес доставки")

            selected_products = {}
            total = 0.0
            for product_id, quantity in quantities.items():
                product = self.products.get_by_id(product_id, conn)
                if not product or not product.is_active:
                    raise NotFoundError(f"Товар с ID {product_id} не найден или отключён")
                if not math.isfinite(float(product.price)) or float(product.price) < 0:
                    raise ConflictError(f"У товара с ID {product_id} некорректная цена")
                if product.stock_quantity < quantity:
                    raise ConflictError(
                        f"Недостаточно товара «{product.name}»: на складе {product.stock_quantity}, требуется {quantity}"
                    )
                selected_products[product_id] = product
                total += float(product.price) * quantity

            if not math.isfinite(total):
                raise ValidationError("Итоговая стоимость заказа выходит за допустимые пределы")

            order = self.orders.create(
                customer_id, round(total, 2), payment_method.strip(),
                delivery_method.strip(), address, "Новый", conn
            )
            for product_id, quantity in quantities.items():
                product = selected_products[product_id]
                self.items.create(order.order_id, product_id, quantity, product.price, conn)
                self.products.update(
                    product_id, name=product.name, description=product.description,
                    price=product.price, stock_quantity=product.stock_quantity - quantity,
                    is_active=product.is_active, conn=conn
                )
            self.history.create(order.order_id, None, "Новый", None, "Заказ создан клиентом", conn)
            return self.orders.get_by_id(order.order_id, conn)

    def list_customer_orders(self, customer_id: int):
        if not self.customers.get_by_id(customer_id):
            raise NotFoundError("Клиент не найден")
        return self.orders.get_by_customer(customer_id)

    def list_all_orders(self, actor_user_id: int):
        self._require_employee(actor_user_id)
        return self.orders.get_all()

    def change_status(self, order_id: int, new_status: str, actor_user_id: int,
                      comment: str | None = None):
        if new_status not in STATUSES:
            raise ValidationError("Неизвестный статус заказа")
        with get_connection() as conn:
            employee = self._require_employee(actor_user_id, conn)
            order = self.orders.get_by_id(order_id, conn)
            if not order:
                raise NotFoundError("Заказ не найден")
            return self._change_status_in_transaction(order, new_status, employee.employee_id, comment, conn)

    def cancel_by_customer(self, order_id: int, customer_user_id: int):
        with get_connection() as conn:
            customer = self.customers.get_by_user_id(customer_user_id, conn)
            if not customer:
                raise NotFoundError("Профиль клиента не найден")
            order = self.orders.get_by_id(order_id, conn)
            if not order or order.customer_id != customer.customer_id:
                raise NotFoundError("Заказ не найден")
            return self._change_status_in_transaction(order, "Отменён", None, "Отменён клиентом", conn)

    def get_order_items(self, order_id: int):
        if not self.orders.get_by_id(order_id):
            raise NotFoundError("Заказ не найден")
        return self.items.get_by_order(order_id)

    def get_order_history(self, order_id: int):
        if not self.orders.get_by_id(order_id):
            raise NotFoundError("Заказ не найден")
        return self.history.get_by_order(order_id)

    def _require_employee(self, actor_user_id: int, conn=None):
        from inetshop.repositories import UserRepository
        user = UserRepository().get_by_id(actor_user_id, conn)
        employee = self.employees.get_by_user_id(actor_user_id, conn)
        if not user or user.role not in {"manager", "admin"} or not employee or not employee.is_active:
            raise PermissionDeniedError("Операция доступна только активному сотруднику")
        return employee

    def _change_status_in_transaction(self, order, new_status: str, employee_id,
                                       comment: str | None, conn):
        if new_status == order.status:
            raise ConflictError("Заказ уже имеет этот статус")
        if new_status not in ALLOWED_TRANSITIONS.get(order.status, set()):
            raise ConflictError(f"Недопустимый переход статуса: {order.status} → {new_status}")
        if new_status == "Отменён":
            # До сборки заказ можно отменить; остатки возвращаются на склад.
            for item in self.items.get_by_order(order.order_id, conn):
                product = self.products.get_by_id(item.product_id, conn)
                if product:
                    self.products.update(
                        product.product_id, name=product.name, description=product.description,
                        price=product.price, stock_quantity=product.stock_quantity + item.quantity,
                        is_active=product.is_active, conn=conn
                    )
        updated = self.orders.update(
            order.order_id, status=new_status, total_amount=order.total_amount,
            payment_method=order.payment_method, delivery_method=order.delivery_method,
            delivery_address=order.delivery_address, conn=conn
        )
        self.history.create(order.order_id, order.status, new_status, employee_id, comment, conn)
        return updated
