from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "src"))

from inetshop.database import get_connection, get_db_path, initialize_database
from inetshop.export_service import export_orders
from inetshop.models import User
from inetshop.repositories import EmployeeRepository, ProductRepository
from inetshop.services import (
    AuthService, OrderService, ProductService, ValidationError,
    PermissionDeniedError,
)


class HardeningAndExportTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "orders.db")
        self.env = patch.dict(os.environ, {"INETSHOP_DB_PATH": self.db_path})
        self.env.start()
        initialize_database()
        self.auth = AuthService()
        self.orders = OrderService()
        self.products = ProductRepository()
        self.employees = EmployeeRepository()
        self.admin = self.auth.bootstrap_admin("admin", "AdminPass123", "Администратор")
        self.customer_user, self.customer = self.auth.register_customer(
            "customer", "Customer123", "Иван Иванов", "+79990000001",
            "ivan@example.ru", "Москва, Тестовая улица, 1",
        )
        self.product = self.products.create("Тестовый товар", "Описание", 125.50, 10)

    def tearDown(self):
        self.env.stop()
        self.temp_dir.cleanup()

    def test_inactive_admin_cannot_create_staff(self):
        with get_connection() as conn:
            conn.execute(
                "UPDATE employees SET is_active = 0 WHERE user_id = ?",
                (self.admin.user_id,),
            )
        with self.assertRaises(PermissionDeniedError):
            self.auth.create_staff(
                self.admin.user_id, "manager", "ManagerPass123", "Менеджер", "manager"
            )

    def test_staff_without_active_employee_profile_cannot_authenticate(self):
        manager = self.auth.create_staff(
            self.admin.user_id, "manager", "ManagerPass123", "Менеджер", "manager"
        )
        with get_connection() as conn:
            conn.execute(
                "UPDATE employees SET is_active = 0 WHERE user_id = ?",
                (manager.user_id,),
            )
        self.assertIsNone(self.auth.authenticate("manager", "ManagerPass123"))

    def test_product_validation_rejects_non_finite_prices_and_bad_stock(self):
        service = ProductService()
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(price=value):
                with self.assertRaises(ValidationError):
                    service.create_product(self.admin.user_id, "Некорректный", None, value, 1)
        for stock in (True, 1.5, -1):
            with self.subTest(stock=stock):
                with self.assertRaises(ValidationError):
                    service.create_product(self.admin.user_id, "Некорректный", None, 10, stock)

    def test_order_validation_rejects_fractional_quantity_and_id(self):
        with self.assertRaises(ValidationError):
            self.orders.place_order(
                self.customer.customer_id, [(self.product.product_id, 1.5)], "Карта", "Курьер"
            )
        with self.assertRaises(ValidationError):
            self.orders.place_order(
                self.customer.customer_id, [(float(self.product.product_id), 1)], "Карта", "Курьер"
            )
        self.assertEqual(self.products.get_by_id(self.product.product_id).stock_quantity, 10)

    def test_export_writes_valid_json_csv_xml_and_yaml(self):
        self.orders.place_order(
            self.customer.customer_id, [(self.product.product_id, 2)], "Карта", "Курьер"
        )
        out = Path(self.temp_dir.name) / "out"
        count, paths = export_orders(get_db_path(), out)
        self.assertEqual(count, 1)
        self.assertEqual(set(paths), {"data.json", "data.csv", "data.xml", "data.yaml"})

        json_data = json.loads(paths["data.json"].read_text(encoding="utf-8"))
        self.assertEqual(len(json_data), 1)
        self.assertEqual(json_data[0]["customer"]["full_name"], "Иван Иванов")
        self.assertEqual(json_data[0]["items"][0]["quantity"], 2)

        with paths["data.csv"].open(encoding="utf-8-sig", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(len(csv_rows), 1)
        self.assertIn("customer.full_name", csv_rows[0])

        xml_root = ET.parse(paths["data.xml"]).getroot()
        self.assertEqual(len(xml_root.findall("order")), 1)
        self.assertEqual(xml_root.findtext("order/customer/full_name"), "Иван Иванов")

        yaml_text = paths["data.yaml"].read_text(encoding="utf-8")
        self.assertIn("customer:", yaml_text)
        self.assertIn("Иван Иванов", yaml_text)
        self.assertIn("status_history:", yaml_text)


if __name__ == "__main__":
    unittest.main()
