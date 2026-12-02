from inetshop.database import initialize_database
from inetshop.ui import ConsoleApp


def main() -> None:
    path = initialize_database()
    print(f"База данных: {path}")
    ConsoleApp().run()
