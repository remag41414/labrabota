from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from inetshop.lr4.database import initialize_database, get_connection
from inetshop.lr4.models import User, Customer, Employee, Product, Order, OrderItem, OrderStatusHistory
from inetshop.lr4.repositories import (
    UserRepository, CustomerRepository, EmployeeRepository, ProductRepository,
    OrderRepository, OrderItemRepository, OrderStatusHistoryRepository,
)
from inetshop.lr4.services import AuthService, OrderService, ProductService, ValidationError, ConflictError


class Lab4Tests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_orders.db")
        self.env = patch.dict(os.environ, {"INETSHOP_DB_PATH": self.db_path})
        self.env.start()
        initialize_database()
        self.users = UserRepository()
        self.customers = CustomerRepository()
        self.employees = EmployeeRepository()
        self.products = ProductRepository()
        self.orders = OrderRepository()
        self.items = OrderItemRepository()
        self.history = OrderStatusHistoryRepository()
        self.auth = AuthService()
        self.order_service = OrderService()
        self.product_service = ProductService()
        self.admin = self.auth.bootstrap_admin("admin", "AdminPass123", "Администратор Тестовый")
        self.user, self.customer = self.auth.register_customer(
            "customer1", "Customer123", "Иван Иванов", "+79990000001",
            "ivan@example.ru", "Москва, улица Тестовая, 1"
        )
        self.product = self.products.create("Тестовый товар", "Описание", 100.0, 10)

    def tearDown(self):
        self.env.stop()
        self.temp_dir.cleanup()

    def test_dataclasses_cover_all_tables(self):
        self.assertIsInstance(self.users.get_by_id(self.user.user_id), User)
        self.assertIsInstance(self.customers.get_by_id(self.customer.customer_id), Customer)
        self.assertIsInstance(self.employees.get_by_user_id(self.admin.user_id), Employee)
        self.assertIsInstance(self.products.get_by_id(self.product.product_id), Product)

    def test_registration_login_and_role_checks(self):
        self.assertIsNotNone(self.auth.authenticate("customer1", "Customer123"))
        self.assertIsNone(self.auth.authenticate("customer1", "wrong-password"))
        with self.assertRaises(ValidationError):
            self.auth.register_customer("x", "123", "", "", "", "")
        with self.assertRaises(ConflictError):
            self.auth.register_customer(
                "customer1", "AnotherPass123", "Иван Иванов", "+7", "ivan2@example.ru", "Адрес"
            )

    def test_create_order_reduces_stock_and_cancel_restores_it(self):
        order = self.order_service.place_order(
            self.customer.customer_id, [(self.product.product_id, 2)],
            "Карта", "Курьер", None
        )
        self.assertIsInstance(order, Order)
        self.assertEqual(order.total_amount, 200.0)
        self.assertEqual(self.products.get_by_id(self.product.product_id).stock_quantity, 8)
        self.assertEqual(len(self.items.get_by_order(order.order_id)), 1)
        self.assertEqual(len(self.history.get_by_order(order.order_id)), 1)
        cancelled = self.order_service.cancel_by_customer(order.order_id, self.user.user_id)
        self.assertEqual(cancelled.status, "Отменён")
        self.assertEqual(self.products.get_by_id(self.product.product_id).stock_quantity, 10)

    def test_stock_validation_rolls_back_order(self):
        with self.assertRaises(ConflictError):
            self.order_service.place_order(
                self.customer.customer_id, [(self.product.product_id, 99)],
                "Карта", "Курьер"
            )
        self.assertEqual(len(self.orders.get_all()), 0)
        self.assertEqual(self.products.get_by_id(self.product.product_id).stock_quantity, 10)

    def test_status_workflow_requires_employee_and_logs_history(self):
        manager = self.auth.create_staff(
            self.admin.user_id, "manager", "ManagerPass123", "Менеджер Тестовый", "manager"
        )
        order = self.order_service.place_order(
            self.customer.customer_id, [(self.product.product_id, 1)], "Карта", "Самовывоз"
        )
        updated = self.order_service.change_status(order.order_id, "В обработке", manager.user_id)
        self.assertEqual(updated.status, "В обработке")
        self.assertEqual(len(self.history.get_by_order(order.order_id)), 2)
        with self.assertRaises(ConflictError):
            self.order_service.change_status(order.order_id, "Доставлен", manager.user_id)

    def test_product_service_checks_role_and_values(self):
        created = self.product_service.create_product(self.admin.user_id, "Новый", None, 50, 3)
        self.assertIsInstance(created, Product)
        with self.assertRaises(ValidationError):
            self.product_service.create_product(self.admin.user_id, "", None, 10, 1)
        with self.assertRaises(Exception):
            self.product_service.create_product(self.user.user_id, "Нельзя", None, 10, 1)

    def test_crud_repositories_for_orders_items_history(self):
        order = self.orders.create(self.customer.customer_id, 100, "Карта", "Курьер", "Адрес")
        item = self.items.create(order.order_id, self.product.product_id, 1, 100)
        updated_item = self.items.update(item.order_item_id, quantity=2, unit_price=90)
        self.assertEqual(updated_item.quantity, 2)
        self.assertTrue(self.items.delete(item.order_item_id))
        history = self.history.create(order.order_id, None, "Новый", None, "Создан")
        updated_history = self.history.update(
            history.history_id, old_status=None, new_status="В обработке", employee_id=None,
            comment="Изменено"
        )
        self.assertEqual(updated_history.new_status, "В обработке")
        self.assertTrue(self.history.delete(history.history_id))
        updated_order = self.orders.update(
            order.order_id, status="В обработке", total_amount=100, payment_method="Карта",
            delivery_method="Курьер", delivery_address="Адрес"
        )
        self.assertEqual(updated_order.status, "В обработке")
        self.assertTrue(self.orders.delete(order.order_id))

    def test_product_and_profile_crud(self):
        p = self.products.create("Ещё один", None, 20, 2)
        self.assertEqual(self.products.update(
            p.product_id, name="Обновлённый", description="описание", price=25,
            stock_quantity=4, is_active=1
        ).name, "Обновлённый")
        self.assertTrue(self.products.delete(p.product_id))
        self.assertTrue(self.customers.update(
            self.customer.customer_id, full_name="Иван Петров", phone="123", email="new@example.ru",
            delivery_address="Новый адрес"
        ))
        self.assertTrue(self.employees.update(
            self.employees.get_by_user_id(self.admin.user_id).employee_id,
            full_name="Администратор", position="admin", is_active=1
        ))

    def test_crud_user_customer_employee_repositories(self):
        # User CRUD: создаём отдельного пользователя без связанных профилей.
        orphan = self.users.create("orphan", "customer", self.auth.hash_password("OrphanPass123"))
        self.assertEqual(self.users.get_by_login("ORPHAN").user_id, orphan.user_id)
        updated_user = self.users.update(
            orphan.user_id, login="orphan2", role="customer",
            password_hash=self.auth.hash_password("OrphanPass456")
        )
        self.assertEqual(updated_user.login, "orphan2")
        self.assertTrue(any(u.user_id == orphan.user_id for u in self.users.get_all()))

        # Customer CRUD and FK relationship to user.
        customer_user = self.users.create("temp_customer", "customer", self.auth.hash_password("TempPass123"))
        profile = self.customers.create(
            customer_user.user_id, "Тест Клиент", "123", "temp@example.ru", "Адрес"
        )
        self.assertEqual(self.customers.get_by_user_id(customer_user.user_id).customer_id, profile.customer_id)
        self.assertTrue(any(c.customer_id == profile.customer_id for c in self.customers.get_all()))
        self.assertEqual(
            self.customers.update(profile.customer_id, full_name="Обновлено", phone="456",
                                  email="temp2@example.ru", delivery_address="Новый адрес").full_name,
            "Обновлено",
        )
        self.assertTrue(self.customers.delete(profile.customer_id))
        self.assertTrue(self.users.delete(customer_user.user_id))

        # Employee CRUD.
        employee_user = self.users.create("temp_manager", "manager", self.auth.hash_password("TempPass456"))
        employee = self.employees.create(employee_user.user_id, "Менеджер", "manager", 1)
        self.assertEqual(self.employees.get_by_user_id(employee_user.user_id).employee_id, employee.employee_id)
        self.assertTrue(any(e.employee_id == employee.employee_id for e in self.employees.get_all()))
        self.assertEqual(
            self.employees.update(employee.employee_id, full_name="Старший менеджер",
                                  position="manager", is_active=0).is_active,
            0,
        )
        self.assertTrue(self.employees.delete(employee.employee_id))
        self.assertTrue(self.users.delete(employee_user.user_id))
        self.assertTrue(self.users.delete(orphan.user_id))

    def test_foreign_keys_are_enabled(self):
        with get_connection() as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
