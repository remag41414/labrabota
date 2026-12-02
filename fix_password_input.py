#!/usr/bin/env python3
"""Fix password prompts in the labrabota repository.

The original console used getpass(), which deliberately hides typed characters.
Some IDE/terminal combinations also handle getpass poorly. This patch switches
all password prompts to visible input() and adds an explicit empty-password
message at login. A backup is created before modifying the file.

Run from the repository root:
    py fix_password_input.py --check
    py fix_password_input.py --apply
"""
from __future__ import annotations

import argparse
import ast
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "src" / "inetshop" / "ui" / "console.py"


def patch_source(source: str) -> tuple[str, int]:
    if "def _read_password(" in source:
        if "getpass(" not in source and "from getpass import getpass" not in source:
            return source, 0
        raise RuntimeError("В файле уже есть _read_password(), но сохранились вызовы getpass(). Проверь файл вручную.")

    import_line = "from getpass import getpass\n"
    if import_line not in source:
        raise RuntimeError("Не найден ожидаемый импорт 'from getpass import getpass'. Файл отличается от проверенной версии.")

    count = source.count("getpass(")
    if count < 4:
        raise RuntimeError(f"Ожидалось не менее 4 вызовов getpass(), найдено {count}. Автоматическая замена отменена.")

    source = source.replace(import_line, "")
    source = source.replace("getpass(", "_read_password(")

    helper = '''\n\ndef _read_password(prompt: str) -> str:\n    """Считывает пароль с видимыми символами для совместимости с IDE-терминалами.\n\n    Важно: введённые символы отображаются в консоли. Не используйте такой\n    режим для ввода паролей на чужих или публичных компьютерах.\n    """\n    return input(f"{prompt} [символы отображаются]: ")\n\n\n'''
    marker = "class ConsoleApp:"
    if marker not in source:
        raise RuntimeError("Не найдена точка вставки перед class ConsoleApp.")
    source = source.replace(marker, helper.lstrip() + marker, 1)

    old_login = '''        password = _read_password("Пароль: ")\n        user = self.auth.authenticate(login, password)\n'''
    new_login = '''        password = _read_password("Пароль: ")\n        if not password:\n            print("Пароль не может быть пустым.")\n            return\n        user = self.auth.authenticate(login, password)\n'''
    if old_login not in source:
        raise RuntimeError("Не удалось найти блок входа для добавления проверки пустого пароля.")
    source = source.replace(old_login, new_login, 1)

    # Fail safely if the resulting module is not valid Python.
    ast.parse(source, filename=str(TARGET))
    return source, count


def main() -> int:
    parser = argparse.ArgumentParser(description="Исправление ввода паролей в консольном приложении")
    parser.add_argument("--apply", action="store_true", help="записать исправление в console.py")
    parser.add_argument("--check", action="store_true", help="только проверить, что исправление применимо")
    args = parser.parse_args()

    if not TARGET.is_file():
        print(f"Не найден файл: {TARGET}")
        print("Распакуйте скрипт в корень репозитория labrabota и повторите запуск.")
        return 2

    original = TARGET.read_text(encoding="utf-8")
    try:
        updated, replacements = patch_source(original)
    except RuntimeError as exc:
        print(f"ОШИБКА: {exc}")
        return 2

    if updated == original:
        print("Файл уже исправлен: getpass() не используется.")
        return 0

    print(f"Проверка пройдена. Будет заменено вызовов getpass(): {replacements}")
    print("Все места ввода пароля будут показывать набираемые символы.")
    print("При пустом пароле на экране входа появится отдельное сообщение.")

    if not args.apply:
        print("Ничего не изменено. Для применения выполните: py fix_password_input.py --apply")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = TARGET.with_name(f"console.py.before_password_fix_{stamp}.bak")
    backup.write_text(original, encoding="utf-8", newline="")
    TARGET.write_text(updated, encoding="utf-8", newline="")
    print(f"Исправление применено: {TARGET.relative_to(ROOT)}")
    print(f"Резервная копия: {backup.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
