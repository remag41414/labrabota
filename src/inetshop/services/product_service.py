import math

from inetshop.repositories import ProductRepository, UserRepository, EmployeeRepository
from .errors import ValidationError, NotFoundError, PermissionDeniedError

class ProductService:
    def __init__(self):
        self.products = ProductRepository()
        self.users = UserRepository()
        self.employees = EmployeeRepository()

    def list_products(self, include_inactive=False):
        return self.products.get_all(include_inactive=include_inactive)

    def create_product(self, actor_user_id: int, name: str, description: str | None,
                       price: float, stock_quantity: int):
        self._require_staff(actor_user_id)
        self._validate(name, price, stock_quantity)
        return self.products.create(name.strip(), description, float(price), int(stock_quantity))

    def update_product(self, actor_user_id: int, product_id: int, name: str,
                       description: str | None, price: float, stock_quantity: int,
                       is_active: int = 1):
        self._require_staff(actor_user_id)
        self._validate(name, price, stock_quantity)
        product = self.products.update(
            product_id, name=name.strip(), description=description, price=float(price),
            stock_quantity=int(stock_quantity), is_active=int(bool(is_active))
        )
        if not product:
            raise NotFoundError("Товар не найден")
        return product

    def deactivate_product(self, actor_user_id: int, product_id: int):
        self._require_staff(actor_user_id)
        product = self.products.get_by_id(product_id)
        if not product:
            raise NotFoundError("Товар не найден")
        return self.products.update(
            product_id, name=product.name, description=product.description,
            price=product.price, stock_quantity=product.stock_quantity, is_active=0
        )

    def _require_staff(self, actor_user_id: int):
        user = self.users.get_by_id(actor_user_id)
        employee = self.employees.get_by_user_id(actor_user_id)
        if not user or user.role not in {"manager", "admin"} or not employee or not employee.is_active:
            raise PermissionDeniedError("Управление товарами доступно только сотрудникам")

    @staticmethod
    def _validate(name, price, stock_quantity):
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("Название товара не может быть пустым")
        try:
            numeric_price = float(price)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValidationError("Цена должна быть числом") from exc
        if not math.isfinite(numeric_price) or numeric_price < 0:
            raise ValidationError("Цена должна быть конечным неотрицательным числом")
        if (
            isinstance(stock_quantity, bool)
            or not isinstance(stock_quantity, int)
            or stock_quantity < 0
        ):
            raise ValidationError("Остаток должен быть неотрицательным целым числом")
