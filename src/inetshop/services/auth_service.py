from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import sqlite3

from inetshop.database import get_connection
from inetshop.repositories import UserRepository, CustomerRepository, EmployeeRepository
from inetshop.models import User, Customer
from .errors import ValidationError, ConflictError, NotFoundError, PermissionDeniedError


class AuthService:
    """Регистрация, вход и разграничение ролей. Пароли хранятся только в виде PBKDF2-хеша."""
    ITERATIONS = 240_000

    def __init__(self):
        self.users = UserRepository()
        self.customers = CustomerRepository()
        self.employees = EmployeeRepository()

    @classmethod
    def hash_password(cls, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, cls.ITERATIONS)
        return "pbkdf2_sha256${}${}${}".format(
            cls.ITERATIONS,
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )

    @staticmethod
    def verify_password(password: str, encoded: str) -> bool:
        try:
            algorithm, iterations, salt_b64, digest_b64 = encoded.split("$", 3)
            if algorithm != "pbkdf2_sha256":
                return False
            salt = base64.b64decode(salt_b64.encode("ascii"))
            expected = base64.b64decode(digest_b64.encode("ascii"))
            actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _validate_login_password(login: str, password: str) -> None:
        if not login or not login.strip():
            raise ValidationError("Логин не может быть пустым")
        if len(login.strip()) < 3:
            raise ValidationError("Логин должен содержать не менее 3 символов")
        if not password or len(password) < 8:
            raise ValidationError("Пароль должен содержать не менее 8 символов")

    def register_customer(self, login: str, password: str, full_name: str,
                          phone: str, email: str, delivery_address: str) -> tuple[User, Customer]:
        self._validate_login_password(login, password)
        required = {"ФИО": full_name, "Телефон": phone, "Email": email, "Адрес": delivery_address}
        missing = [label for label, value in required.items() if not value or not value.strip()]
        if missing:
            raise ValidationError("Не заполнены поля: " + ", ".join(missing))
        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise ValidationError("Укажите корректный email")

        try:
            with get_connection() as conn:
                if self.users.get_by_login(login.strip(), conn):
                    raise ConflictError("Пользователь с таким логином уже существует")
                if any(c.email.lower() == email.strip().lower() for c in self.customers.get_all(conn)):
                    raise ConflictError("Пользователь с таким email уже существует")
                user = self.users.create(
                    login.strip(), "customer", self.hash_password(password), conn
                )
                customer = self.customers.create(
                    user.user_id, full_name.strip(), phone.strip(), email.strip().lower(),
                    delivery_address.strip(), conn
                )
                return user, customer
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Не удалось зарегистрировать пользователя: {exc}") from exc

    def bootstrap_admin(self, login: str, password: str, full_name: str) -> User:
        """Создаёт первого администратора, только если администраторов ещё нет."""
        self._validate_login_password(login, password)
        if not full_name or not full_name.strip():
            raise ValidationError("ФИО администратора не может быть пустым")
        with get_connection() as conn:
            if any(u.role == "admin" and u.password_hash for u in self.users.get_all(conn)):
                raise ConflictError("Первый администратор уже создан")
            if self.users.get_by_login(login.strip(), conn):
                raise ConflictError("Такой логин уже существует")
            user = self.users.create(login.strip(), "admin", self.hash_password(password), conn)
            self.employees.create(user.user_id, full_name.strip(), "admin", 1, conn)
            return user

    def create_staff(self, actor_user_id: int, login: str, password: str,
                     full_name: str, position: str) -> User:
        self._validate_login_password(login, password)
        if position not in {"manager", "admin"}:
            raise ValidationError("Роль сотрудника должна быть manager или admin")
        if not full_name or not full_name.strip():
            raise ValidationError("ФИО сотрудника не может быть пустым")
        with get_connection() as conn:
            actor = self.users.get_by_id(actor_user_id, conn)
            employee = self.employees.get_by_user_id(actor_user_id, conn)
            if (
                not actor
                or actor.role != "admin"
                or not employee
                or not employee.is_active
            ):
                raise PermissionDeniedError(
                    "Создавать сотрудников может только активный администратор"
                )
            if self.users.get_by_login(login.strip(), conn):
                raise ConflictError("Такой логин уже существует")
            user = self.users.create(login.strip(), position, self.hash_password(password), conn)
            self.employees.create(user.user_id, full_name.strip(), position, 1, conn)
            return user

    def authenticate(self, login: str, password: str) -> User | None:
        user = self.users.get_by_login(login.strip()) if login else None
        if not user or not user.password_hash:
            return None
        if user.role in {"manager", "admin"}:
            employee = self.employees.get_by_user_id(user.user_id)
            # Учётная запись сотрудника без профиля или с отключённым профилем
            # не должна получать доступ к меню сотрудника.
            if not employee or not employee.is_active:
                return None
        return user if self.verify_password(password, user.password_hash) else None

    def get_customer_profile(self, user_id: int) -> Customer:
        customer = self.customers.get_by_user_id(user_id)
        if not customer:
            raise NotFoundError("Профиль клиента не найден")
        return customer
