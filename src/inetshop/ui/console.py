from __future__ import annotations


from inetshop.repositories import UserRepository
from inetshop.services import (
    AuthService, OrderService, ProductService, ReportService, DomainError
)


def _read_password(prompt: str) -> str:
    """Считывает пароль с видимыми символами для совместимости с IDE-терминалами.

    Важно: введённые символы отображаются в консоли. Не используйте такой
    режим для ввода паролей на чужих или публичных компьютерах.
    """
    return input(f"{prompt} [символы отображаются]: ")


class ConsoleApp:
    def __init__(self):
        self.auth = AuthService()
        self.orders = OrderService()
        self.products = ProductService()
        self.reports = ReportService()
        self.users = UserRepository()

    def run(self) -> None:
        self._ensure_first_admin()
        while True:
            print("\n=== Учёт заказов интернет-магазина ===")
            print("1. Войти")
            print("2. Регистрация клиента")
            print("0. Выход")
            choice = input("Выберите действие: ").strip()
            if choice == "1":
                self._login()
            elif choice == "2":
                self._register_customer()
            elif choice == "0":
                print("Работа завершена.")
                return
            else:
                print("Неизвестный пункт меню.")

    def _ensure_first_admin(self):
        admins = [u for u in self.users.get_all() if u.role == "admin" and u.password_hash]
        if admins:
            return
        print("\nПервый запуск: необходимо создать учётную запись администратора.")
        while True:
            login = input("Логин администратора: ").strip()
            password = _read_password("Пароль (не менее 8 символов): ")
            full_name = input("ФИО администратора: ").strip()
            try:
                self.auth.bootstrap_admin(login, password, full_name)
                print("Администратор создан. Теперь можно войти в систему.")
                return
            except (DomainError, ValueError) as exc:
                print(f"Ошибка: {exc}")

    def _register_customer(self):
        print("\n--- Регистрация клиента ---")
        try:
            _, customer = self.auth.register_customer(
                input("Логин: ").strip(), _read_password("Пароль: "),
                input("ФИО: ").strip(), input("Телефон: ").strip(),
                input("Email: ").strip(), input("Адрес доставки: ").strip(),
            )
            print(f"Регистрация завершена. Номер профиля клиента: {customer.customer_id}")
        except DomainError as exc:
            print(f"Ошибка регистрации: {exc}")

    def _login(self):
        login = input("Логин: ").strip()
        password = _read_password("Пароль: ")
        if not password:
            print("Пароль не может быть пустым.")
            return
        user = self.auth.authenticate(login, password)
        if not user:
            print("Неверный логин/пароль или учётная запись сотрудника отключена.")
            return
        print(f"\nВход выполнен. Роль: {user.role}")
        if user.role == "customer":
            self._customer_menu(user)
        elif user.role in {"manager", "admin"}:
            self._staff_menu(user)

    def _customer_menu(self, user):
        while True:
            print("\n--- Меню клиента ---")
            print("1. Каталог товаров")
            print("2. Оформить заказ")
            print("3. Мои заказы и история статусов")
            print("4. Отменить заказ")
            print("0. Выйти из учётной записи")
            choice = input("Выберите действие: ").strip()
            try:
                customer = self.auth.get_customer_profile(user.user_id)
                if choice == "1":
                    self._show_products()
                elif choice == "2":
                    self._create_order(customer)
                elif choice == "3":
                    self._show_customer_orders(customer.customer_id)
                elif choice == "4":
                    order_id = self._read_int("Номер заказа: ")
                    order = self.orders.cancel_by_customer(order_id, user.user_id)
                    print(f"Заказ №{order.order_id} отменён, складские остатки восстановлены.")
                elif choice == "0":
                    return
                else:
                    print("Неизвестный пункт меню.")
            except (DomainError, ValueError) as exc:
                print(f"Ошибка: {exc}")

    def _staff_menu(self, user):
        while True:
            print(f"\n--- Меню сотрудника ({user.role}) ---")
            print("1. Все заказы")
            print("2. Изменить статус заказа")
            print("3. Каталог и склад")
            print("4. Отчёт по продажам")
            print("5. Экспорт заказов (CSV)")
            print("6. Экспорт заказов (JSON)")
            if user.role == "admin":
                print("7. Создать учётную запись сотрудника")
                print("8. Список пользователей")
            print("0. Выйти из учётной записи")
            choice = input("Выберите действие: ").strip()
            try:
                if choice == "1":
                    self._show_all_orders(user.user_id)
                elif choice == "2":
                    self._change_order_status(user.user_id)
                elif choice == "3":
                    self._product_menu(user.user_id)
                elif choice == "4":
                    print(self.reports.sales_summary())
                elif choice == "5":
                    print(f"Файл сохранён: {self.reports.export_orders_csv('exports/orders.csv')}")
                elif choice == "6":
                    print(f"Файл сохранён: {self.reports.export_orders_json('exports/orders.json')}")
                elif choice == "7" and user.role == "admin":
                    self._create_staff(user.user_id)
                elif choice == "8" and user.role == "admin":
                    self._show_users()
                elif choice == "0":
                    return
                else:
                    print("Неизвестный пункт меню.")
            except (DomainError, ValueError) as exc:
                print(f"Ошибка: {exc}")

    def _show_products(self):
        products = self.products.list_products()
        print("\nID | Название | Цена | Остаток")
        for p in products:
            print(f"{p.product_id} | {p.name} | {p.price:.2f} | {p.stock_quantity}")
        if not products:
            print("Каталог пока пуст.")

    def _create_order(self, customer):
        self._show_products()
        print("Введите позиции в формате ID:количество. Пустая строка завершает ввод.")
        items = []
        while True:
            line = input("Товар (например, 1:2): ").strip()
            if not line:
                break
            try:
                product_id, quantity = line.split(":", 1)
                items.append((int(product_id), int(quantity)))
            except ValueError:
                print("Неверный формат. Пример: 1:2")
        if not items:
            print("Заказ не создан: позиции не указаны.")
            return
        order = self.orders.place_order(
            customer.customer_id, items,
            input("Способ оплаты: ").strip(),
            input("Способ доставки: ").strip(),
            input(f"Адрес доставки [{customer.delivery_address}]: ").strip() or customer.delivery_address,
        )
        print(f"Создан заказ №{order.order_id} на сумму {order.total_amount:.2f} руб.")

    def _show_customer_orders(self, customer_id):
        orders = self.orders.list_customer_orders(customer_id)
        if not orders:
            print("Заказов пока нет.")
            return
        for order in orders:
            print(f"\nЗаказ №{order.order_id}: {order.status}; {order.total_amount:.2f} руб.; {order.created_at}")
            for item in self.orders.get_order_items(order.order_id):
                print(f"  Товар ID {item.product_id}: {item.quantity} шт. × {item.unit_price:.2f}")
            print("  История:")
            for h in self.orders.get_order_history(order.order_id):
                print(f"    {h.changed_at}: {h.old_status or '—'} → {h.new_status} ({h.comment or ''})")

    def _show_all_orders(self, actor_user_id):
        orders = self.orders.list_all_orders(actor_user_id)
        if not orders:
            print("Заказов нет.")
            return
        for o in orders:
            print(f"№{o.order_id} | клиент ID {o.customer_id} | {o.status} | {o.total_amount:.2f} руб. | {o.created_at}")

    def _change_order_status(self, actor_user_id):
        order_id = self._read_int("Номер заказа: ")
        print("Доступные статусы: Новый, В обработке, Оплачен, Собран, Отгружен, Доставлен, Отменён")
        status = input("Новый статус: ").strip()
        comment = input("Комментарий (необязательно): ").strip() or None
        order = self.orders.change_status(order_id, status, actor_user_id, comment)
        print(f"Статус заказа №{order.order_id} изменён на «{order.status}».")

    def _product_menu(self, actor_user_id):
        while True:
            print("\n--- Товары и склад ---")
            print("1. Показать товары")
            print("2. Добавить товар")
            print("3. Обновить товар/остаток")
            print("4. Отключить товар")
            print("0. Назад")
            choice = input("Выберите действие: ").strip()
            try:
                if choice == "1":
                    self._show_products()
                elif choice == "2":
                    self.products.create_product(
                        actor_user_id, input("Название: ").strip(),
                        input("Описание: ").strip() or None,
                        float(input("Цена: ").replace(",", ".")),
                        self._read_int("Количество на складе: "),
                    )
                    print("Товар добавлен.")
                elif choice == "3":
                    pid = self._read_int("ID товара: ")
                    old = next((p for p in self.products.list_products(True) if p.product_id == pid), None)
                    if not old:
                        print("Товар не найден.")
                        continue
                    self.products.update_product(
                        actor_user_id, pid,
                        input(f"Название [{old.name}]: ").strip() or old.name,
                        input(f"Описание [{old.description or ''}]: ").strip() or old.description,
                        float((input(f"Цена [{old.price}]: ").strip() or str(old.price)).replace(",", ".")),
                        int(input(f"Остаток [{old.stock_quantity}]: ").strip() or old.stock_quantity),
                        old.is_active,
                    )
                    print("Товар обновлён.")
                elif choice == "4":
                    self.products.deactivate_product(actor_user_id, self._read_int("ID товара: "))
                    print("Товар отключён.")
                elif choice == "0":
                    return
                else:
                    print("Неизвестный пункт меню.")
            except (DomainError, ValueError) as exc:
                print(f"Ошибка: {exc}")

    def _create_staff(self, actor_user_id):
        position = input("Роль сотрудника (manager/admin): ").strip().lower()
        user = self.auth.create_staff(
            actor_user_id,
            input("Логин: ").strip(), _read_password("Пароль: "),
            input("ФИО: ").strip(), position,
        )
        print(f"Создан сотрудник ID {user.user_id}, роль {user.role}.")

    def _show_users(self):
        for u in self.users.get_all():
            print(f"{u.user_id} | {u.login} | {u.role} | {u.created_at}")

    @staticmethod
    def _read_int(prompt: str) -> int:
        value = int(input(prompt))
        if value <= 0:
            raise ValueError("Введите положительное целое число")
        return value
