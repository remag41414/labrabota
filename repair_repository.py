#!/usr/bin/env python3
"""Безопасное исправление импортов и пути к БД в проекте labrabota.

По умолчанию работает в режиме предварительного просмотра и ничего не записывает.
Для применения изменений запустите: py -3 repair_repository.py --apply
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMPORT_OLD = "inetshop.lr4."
IMPORT_NEW = "inetshop."
CONNECTION_RELATIVE = Path("src/inetshop/database/connection.py")
OLD_ROOT_EXPR = "Path(__file__).resolve().parents[4]"
NEW_ROOT_EXPR = "Path(__file__).resolve().parents[3]"


def python_files() -> list[Path]:
    candidates: set[Path] = set()
    for name in ("init_db.py", "run_lab4.py", "run_export.py"):
        path = ROOT / name
        if path.is_file():
            candidates.add(path)
    for folder in (ROOT / "src", ROOT / "tests"):
        if folder.is_dir():
            candidates.update(
                p for p in folder.rglob("*.py")
                if not any(part in {"__pycache__", ".venv", "venv", "env"} for part in p.parts)
            )
    return sorted(candidates)


def transform(path: Path, text: str) -> tuple[str, int, int]:
    import_count = text.count(IMPORT_OLD)
    updated = text.replace(IMPORT_OLD, IMPORT_NEW)
    path_count = 0
    if path.resolve() == (ROOT / CONNECTION_RELATIVE).resolve():
        path_count = updated.count(OLD_ROOT_EXPR)
        updated = updated.replace(OLD_ROOT_EXPR, NEW_ROOT_EXPR)
    return updated, import_count, path_count


def main() -> int:
    parser = argparse.ArgumentParser(description="Исправление структуры импортов проекта labrabota")
    parser.add_argument(
        "--apply", action="store_true",
        help="записать изменения; без этого параметра выполняется только предварительный просмотр",
    )
    args = parser.parse_args()

    changes: list[tuple[Path, str, int, int]] = []
    total_imports = 0
    total_paths = 0

    for path in python_files():
        try:
            original = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"ПРОПУСК (не UTF-8): {path.relative_to(ROOT)}")
            continue
        updated, import_count, path_count = transform(path, original)
        if updated != original:
            changes.append((path, updated, import_count, path_count))
            total_imports += import_count
            total_paths += path_count

    if not changes:
        print("Исправления не требуются: проблемные шаблоны не найдены.")
        return 0

    print("План исправления репозитория:")
    for path, _updated, import_count, path_count in changes:
        details = []
        if import_count:
            details.append(f"импорты: {import_count}")
        if path_count:
            details.append(f"путь к БД: {path_count}")
        print(f"  {path.relative_to(ROOT)} — " + ", ".join(details))
    print(f"Всего замен импортов: {total_imports}; исправлений пути к БД: {total_paths}.")

    if not args.apply:
        print("\nЭто только предварительный просмотр. Для записи изменений выполните:")
        print("  py -3 repair_repository.py --apply")
        return 0

    for path, updated, _import_count, _path_count in changes:
        path.write_text(updated, encoding="utf-8", newline="")
    print(f"\nИзменения применены к {len(changes)} файлам.")
    print("Следующий шаг: запустить init_db.py и тесты по инструкции README_LR6.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
