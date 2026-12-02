#!/usr/bin/env python3
"""Apply reviewed fixes to a local clone of remag41414/labrabota.

Run from the repository root:
    python apply_fixes.py --check   # preview only
    python apply_fixes.py --apply   # write changes

The script refuses to make a partial update if expected source fragments differ.
It creates .bak copies before changing existing files.
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent

REPLACEMENTS = {
    Path("src/inetshop/services/auth_service.py"): [
        (
            '''            actor = self.users.get_by_id(actor_user_id, conn)\n            if not actor or actor.role != "admin":\n                raise PermissionDeniedError("Создавать сотрудников может только администратор")\n''',
            '''            actor = self.users.get_by_id(actor_user_id, conn)\n            employee = self.employees.get_by_user_id(actor_user_id, conn)\n            if (\n                not actor\n                or actor.role != "admin"\n                or not employee\n                or not employee.is_active\n            ):\n                raise PermissionDeniedError(\n                    "Создавать сотрудников может только активный администратор"\n                )\n''',
        ),
        (
            '''        employee = self.employees.get_by_user_id(user.user_id) if user.role in {"manager", "admin"} else None\n        if employee and not employee.is_active:\n            return None\n        return user if self.verify_password(password, user.password_hash) else None\n''',
            '''        if user.role in {"manager", "admin"}:\n            employee = self.employees.get_by_user_id(user.user_id)\n            # Учётная запись сотрудника без профиля или с отключённым профилем\n            # не должна получать доступ к меню сотрудника.\n            if not employee or not employee.is_active:\n                return None\n        return user if self.verify_password(password, user.password_hash) else None\n''',
        ),
    ],
    Path("src/inetshop/services/product_service.py"): [
        (
            '''from inetshop.repositories import ProductRepository, UserRepository, EmployeeRepository\nfrom .errors import ValidationError, NotFoundError, PermissionDeniedError\n''',
            '''import math\n\nfrom inetshop.repositories import ProductRepository, UserRepository, EmployeeRepository\nfrom .errors import ValidationError, NotFoundError, PermissionDeniedError\n''',
        ),
        (
            '''    @staticmethod\n    def _validate(name, price, stock_quantity):\n        if not name or not name.strip():\n            raise ValidationError("Название товара не может быть пустым")\n        if float(price) < 0:\n            raise ValidationError("Цена не может быть отрицательной")\n        if int(stock_quantity) < 0:\n            raise ValidationError("Остаток не может быть отрицательным")\n''',
            '''    @staticmethod\n    def _validate(name, price, stock_quantity):\n        if not isinstance(name, str) or not name.strip():\n            raise ValidationError("Название товара не может быть пустым")\n        try:\n            numeric_price = float(price)\n        except (TypeError, ValueError, OverflowError) as exc:\n            raise ValidationError("Цена должна быть числом") from exc\n        if not math.isfinite(numeric_price) or numeric_price < 0:\n            raise ValidationError("Цена должна быть конечным неотрицательным числом")\n        if (\n            isinstance(stock_quantity, bool)\n            or not isinstance(stock_quantity, int)\n            or stock_quantity < 0\n        ):\n            raise ValidationError("Остаток должен быть неотрицательным целым числом")\n''',
        ),
    ],
    Path("src/inetshop/services/order_service.py"): [
        (
            '''from collections import defaultdict\n\nfrom inetshop.database import get_connection\n''',
            '''from collections import defaultdict\nimport math\n\nfrom inetshop.database import get_connection\n''',
        ),
        (
            '''        quantities: dict[int, int] = defaultdict(int)\n        for product_id, quantity in items:\n            if int(quantity) <= 0:\n                raise ValidationError("Количество каждого товара должно быть положительным")\n            quantities[int(product_id)] += int(quantity)\n''',
            '''        quantities: dict[int, int] = defaultdict(int)\n        for product_id, quantity in items:\n            if (\n                isinstance(product_id, bool)\n                or not isinstance(product_id, int)\n                or product_id <= 0\n            ):\n                raise ValidationError("ID товара должен быть положительным целым числом")\n            if (\n                isinstance(quantity, bool)\n                or not isinstance(quantity, int)\n                or quantity <= 0\n            ):\n                raise ValidationError(\n                    "Количество каждого товара должно быть положительным целым числом"\n                )\n            quantities[product_id] += quantity\n''',
        ),
        (
            '''                if not product or not product.is_active:\n                    raise NotFoundError(f"Товар с ID {product_id} не найден или отключён")\n                if product.stock_quantity < quantity:\n''',
            '''                if not product or not product.is_active:\n                    raise NotFoundError(f"Товар с ID {product_id} не найден или отключён")\n                if not math.isfinite(float(product.price)) or float(product.price) < 0:\n                    raise ConflictError(f"У товара с ID {product_id} некорректная цена")\n                if product.stock_quantity < quantity:\n''',
        ),
        (
            '''            order = self.orders.create(\n                customer_id, round(total, 2), payment_method.strip(),\n''',
            '''            if not math.isfinite(total):\n                raise ValidationError("Итоговая стоимость заказа выходит за допустимые пределы")\n\n            order = self.orders.create(\n                customer_id, round(total, 2), payment_method.strip(),\n''',
        ),
    ],
    Path("init_db.py"): [
        (
            '    print("Первого администратора можно создать при запуске run_lab4.py.")\n',
            '    print("Первого администратора можно создать при первом запуске приложения: python -m inetshop.")\n',
        ),
    ],
}

DIAGRAM = r'''@startuml use_cases
' Диаграмма отражает только функции, реализованные в текущем консольном приложении.
title Учёт заказов в интернет-магазине\nВарианты использования
left to right direction
skinparam monochrome true
skinparam shadowing false
skinparam backgroundColor white
skinparam actorStyle stickman

actor "Клиент" as Client
actor "Менеджер" as Manager
actor "Администратор" as Admin

rectangle "Система учёта заказов" {
  usecase "Регистрация клиента" as Register
  usecase "Вход в систему" as Login
  usecase "Просмотр каталога" as Catalog
  usecase "Оформление заказа" as PlaceOrder
  usecase "Просмотр своих заказов\nи истории статусов" as MyOrders
  usecase "Отмена заказа" as CancelOrder

  usecase "Просмотр всех заказов" as AllOrders
  usecase "Изменение статуса заказа" as ChangeStatus
  usecase "Управление товарами\nи остатками" as Products
  usecase "Просмотр отчёта\nпо продажам" as Reports
  usecase "Экспорт заказов\nв CSV и JSON через меню" as ExportMenu

  usecase "Создание учётных записей\nсотрудников" as CreateStaff
  usecase "Просмотр пользователей" as Users
}

Client --> Register
Client --> Login
Client --> Catalog
Client --> PlaceOrder
Client --> MyOrders
Client --> CancelOrder

Manager --> Login
Manager --> AllOrders
Manager --> ChangeStatus
Manager --> Products
Manager --> Reports
Manager --> ExportMenu

Admin --> Login
Admin --> AllOrders
Admin --> ChangeStatus
Admin --> Products
Admin --> Reports
Admin --> ExportMenu
Admin --> CreateStaff
Admin --> Users
@enduml
'''


def main() -> int:
    parser = argparse.ArgumentParser(description="Проверка и применение точечных исправлений labrabota")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="проверить применимость исправлений без записи")
    group.add_argument("--apply", action="store_true", help="сделать резервные копии и применить исправления")
    args = parser.parse_args()

    planned: list[tuple[Path, str]] = []
    errors: list[str] = []
    for relative, substitutions in REPLACEMENTS.items():
        path = ROOT / relative
        if not path.is_file():
            errors.append(f"Не найден файл: {relative.as_posix()}")
            continue
        original = path.read_text(encoding="utf-8")
        updated = original
        for old, new in substitutions:
            count = updated.count(old)
            if count != 1:
                errors.append(
                    f"{relative.as_posix()}: ожидался ровно 1 фрагмент, найдено {count}; файл не изменён"
                )
                break
            updated = updated.replace(old, new, 1)
        else:
            if updated != original:
                planned.append((path, updated))

    diagram_path = ROOT / "doc/diagram.puml"
    if not diagram_path.is_file():
        errors.append("Не найден файл: doc/diagram.puml")
    else:
        diagram_original = diagram_path.read_text(encoding="utf-8")
        if diagram_original != DIAGRAM:
            planned.append((diagram_path, DIAGRAM))

    if errors:
        print("Проверка остановлена. Ничего не записано:")
        for error in errors:
            print(" -", error)
        return 2

    print("План изменений:")
    for path, _ in planned:
        print(" -", path.relative_to(ROOT).as_posix())
    if not args.apply:
        print(f"\nРежим проверки: изменений не записано ({len(planned)} файлов готовы к обновлению).")
        return 0

    for path, updated in planned:
        backup = path.with_suffix(path.suffix + ".bak")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(updated, encoding="utf-8", newline="")
    print(f"\nИсправления применены. Резервные копии созданы. Обновлено файлов: {len(planned)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
