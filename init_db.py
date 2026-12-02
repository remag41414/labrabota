"""Инициализация БД и добавление демонстрационных товаров."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from inetshop.database import initialize_database
from inetshop.repositories import ProductRepository


def main() -> None:
    db_path = initialize_database()
    repo = ProductRepository()
    if not repo.get_all(include_inactive=True):
        samples = [
            ("Беспроводная мышь", "Оптическая мышь, USB-приёмник", 1290.00, 25),
            ("Клавиатура", "Мембранная клавиатура", 2190.00, 18),
            ("Монитор 24 дюйма", "IPS, Full HD", 11990.00, 7),
            ("Наушники", "Проводные стереонаушники", 1790.00, 30),
            ("USB-флеш-накопитель 64 ГБ", "USB 3.0", 690.00, 40),
        ]
        for name, description, price, stock in samples:
            repo.create(name, description, price, stock)
    print(f"База данных готова: {db_path}")
    print(f"Товаров в каталоге: {len(repo.get_all(include_inactive=True))}")
    print("Первого администратора можно создать при первом запуске приложения: python -m inetshop.")


if __name__ == "__main__":
    main()
