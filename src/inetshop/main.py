from inetshop.lr4.database import initialize_database
from inetshop.lr4.ui import ConsoleApp


def main() -> None:
    path = initialize_database()
    print(f"База данных: {path}")
    ConsoleApp().run()
