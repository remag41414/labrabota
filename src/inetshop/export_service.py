"""Экспорт заказов и связанных данных в JSON, CSV, XML и YAML.

В качестве основной сущности используется orders. Связанные сущности:
customers, order_items/products и order_status_history/employees.
Сериализаторы принимают произвольные списки словарей и не зависят от схемы БД.
"""
from __future__ import annotations

import csv
import json
import math
import re
import sqlite3
import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path
from typing import Any, Iterable, Mapping


def _rows_as_dicts(cursor: sqlite3.Cursor) -> list[dict[str, Any]]:
    """Преобразует результат SQL-запроса в список словарей."""
    columns = [description[0] for description in (cursor.description or [])]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def load_orders(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    """Получает все заказы и связанные данные несколькими SQL-запросами.

    Выполняется один запрос для заказов/клиентов, один для позиций/товаров и
    один для истории статусов/сотрудников. Это избегает дублирования заказа
    при JOIN сразу нескольких отношений один-ко-многим.
    """
    connection.row_factory = sqlite3.Row
    orders = _rows_as_dicts(connection.execute(
        """
        SELECT
            o.order_id,
            o.created_at,
            o.status,
            o.total_amount,
            o.payment_method,
            o.delivery_method,
            o.delivery_address,
            c.customer_id,
            c.full_name AS customer_full_name,
            c.phone AS customer_phone,
            c.email AS customer_email,
            c.delivery_address AS customer_registered_address
        FROM orders AS o
        JOIN customers AS c ON c.customer_id = o.customer_id
        ORDER BY o.created_at, o.order_id
        """
    ))

    items = _rows_as_dicts(connection.execute(
        """
        SELECT
            oi.order_id,
            oi.order_item_id,
            oi.quantity,
            oi.unit_price,
            p.product_id,
            p.name AS product_name,
            p.description AS product_description
        FROM order_items AS oi
        JOIN products AS p ON p.product_id = oi.product_id
        ORDER BY oi.order_id, oi.order_item_id
        """
    ))

    history = _rows_as_dicts(connection.execute(
        """
        SELECT
            h.order_id,
            h.history_id,
            h.old_status,
            h.new_status,
            h.changed_at,
            h.comment,
            e.employee_id,
            e.full_name AS employee_full_name,
            e.position AS employee_position
        FROM order_status_history AS h
        LEFT JOIN employees AS e ON e.employee_id = h.employee_id
        ORDER BY h.order_id, h.changed_at, h.history_id
        """
    ))

    items_by_order: dict[int, list[dict[str, Any]]] = {}
    for row in items:
        order_id = int(row.pop("order_id"))
        quantity = int(row["quantity"])
        unit_price = float(row["unit_price"])
        product = {
            "product_id": row.pop("product_id"),
            "name": row.pop("product_name"),
            "description": row.pop("product_description"),
        }
        items_by_order.setdefault(order_id, []).append({
            "order_item_id": row["order_item_id"],
            "product": product,
            "quantity": quantity,
            "unit_price": unit_price,
            "line_total": round(quantity * unit_price, 2),
        })

    history_by_order: dict[int, list[dict[str, Any]]] = {}
    for row in history:
        order_id = int(row.pop("order_id"))
        employee_id = row.pop("employee_id")
        employee_name = row.pop("employee_full_name")
        employee_position = row.pop("employee_position")
        employee = None
        if employee_id is not None:
            employee = {
                "employee_id": employee_id,
                "full_name": employee_name,
                "position": employee_position,
            }
        history_by_order.setdefault(order_id, []).append({
            "history_id": row["history_id"],
            "old_status": row["old_status"],
            "new_status": row["new_status"],
            "changed_at": row["changed_at"],
            "employee": employee,
            "comment": row["comment"],
        })

    result: list[dict[str, Any]] = []
    for row in orders:
        order_id = int(row["order_id"])
        customer = {
            "customer_id": row.pop("customer_id"),
            "full_name": row.pop("customer_full_name"),
            "phone": row.pop("customer_phone"),
            "email": row.pop("customer_email"),
            "registered_address": row.pop("customer_registered_address"),
        }
        order = dict(row)
        order["total_amount"] = float(order["total_amount"])
        order["customer"] = customer
        order["items"] = items_by_order.get(order_id, [])
        order["status_history"] = history_by_order.get(order_id, [])
        result.append(order)
    return result


def _json_value(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def serialize_json(records: Any) -> str:
    """Сериализует произвольные Python-объекты в корректный JSON."""
    return json.dumps(records, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _flatten_record(value: Mapping[str, Any], prefix: str = "") -> OrderedDict[str, Any]:
    """Разворачивает вложенные словари в CSV-колонки; списки хранятся как JSON."""
    result: OrderedDict[str, Any] = OrderedDict()
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(item, Mapping):
            nested = _flatten_record(item, path)
            result.update(nested)
        elif isinstance(item, (list, tuple)):
            result[path] = _json_value(item)
        elif item is None:
            result[path] = ""
        elif isinstance(item, bool):
            result[path] = "true" if item else "false"
        else:
            result[path] = item
    return result


def serialize_csv(records: Iterable[Mapping[str, Any]]) -> str:
    """Преобразует записи в CSV; вложенные списки сохраняются JSON-строкой."""
    flattened = [_flatten_record(record) for record in records]
    fieldnames: list[str] = []
    known: set[str] = set()
    for row in flattened:
        for field in row:
            if field not in known:
                known.add(field)
                fieldnames.append(field)

    from io import StringIO
    buffer = StringIO(newline="")
    if not fieldnames:
        return ""
    writer = csv.DictWriter(
        buffer,
        fieldnames=fieldnames,
        delimiter=",",
        quotechar='"',
        quoting=csv.QUOTE_MINIMAL,
        extrasaction="ignore",
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(flattened)
    return buffer.getvalue()


def _xml_tag(name: str) -> str:
    """Возвращает допустимое XML-имя для ключа словаря."""
    cleaned = re.sub(r"[^A-Za-z0-9_.-]", "_", str(name))
    if not cleaned or not re.match(r"[A-Za-z_]", cleaned):
        cleaned = f"field_{cleaned}"
    return cleaned


def _xml_singular(name: str) -> str:
    known = {
        "orders": "order",
        "items": "item",
        "status_history": "status_change",
        "products": "product",
        "customers": "customer",
        "employees": "employee",
    }
    return known.get(name, "item")


def _append_xml(parent: ET.Element, tag: str, value: Any) -> None:
    node = ET.SubElement(parent, _xml_tag(tag))
    if isinstance(value, Mapping):
        for key, child_value in value.items():
            _append_xml(node, str(key), child_value)
    elif isinstance(value, (list, tuple)):
        singular = _xml_singular(tag)
        for child_value in value:
            _append_xml(node, singular, child_value)
    elif value is None:
        node.set("nil", "true")
    elif isinstance(value, bool):
        node.set("type", "boolean")
        node.text = "true" if value else "false"
    elif isinstance(value, int):
        node.set("type", "integer")
        node.text = str(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("XML не может содержать NaN или Infinity")
        node.set("type", "number")
        node.text = format(value, ".15g")
    else:
        node.text = str(value)


def serialize_xml(records: Iterable[Mapping[str, Any]]) -> str:
    """Сериализует записи в XML с вложенными объектами и повторяющимися узлами."""
    root = ET.Element("orders")
    for record in records:
        _append_xml(root, "order", record)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("YAML не может содержать NaN или Infinity")
        return repr(value)
    # JSON-строка является корректной строкой YAML и безопасна для спецсимволов.
    return json.dumps(str(value), ensure_ascii=False)


def _yaml_key(key: Any) -> str:
    text = str(key)
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", text):
        return text
    return json.dumps(text, ensure_ascii=False)


def _yaml_lines(value: Any, indent: int = 0) -> list[str]:
    pad = " " * indent
    if isinstance(value, Mapping):
        if not value:
            return [pad + "{}"]
        lines: list[str] = []
        for key, child in value.items():
            rendered_key = _yaml_key(key)
            if isinstance(child, Mapping) and child:
                lines.append(f"{pad}{rendered_key}:")
                lines.extend(_yaml_lines(child, indent + 2))
            elif isinstance(child, (list, tuple)) and child:
                lines.append(f"{pad}{rendered_key}:")
                lines.extend(_yaml_lines(child, indent + 2))
            elif isinstance(child, Mapping):
                lines.append(f"{pad}{rendered_key}: {{}}")
            elif isinstance(child, (list, tuple)):
                lines.append(f"{pad}{rendered_key}: []")
            else:
                lines.append(f"{pad}{rendered_key}: {_yaml_scalar(child)}")
        return lines
    if isinstance(value, (list, tuple)):
        if not value:
            return [pad + "[]"]
        lines = []
        for item in value:
            if isinstance(item, Mapping) and item:
                first, *rest = _yaml_lines(item, indent + 2)
                lines.append(pad + "- " + first.lstrip())
                lines.extend(rest)
            elif isinstance(item, (list, tuple)) and item:
                first, *rest = _yaml_lines(item, indent + 2)
                lines.append(pad + "- " + first.lstrip())
                lines.extend(rest)
            elif isinstance(item, Mapping):
                lines.append(pad + "- {}")
            elif isinstance(item, (list, tuple)):
                lines.append(pad + "- []")
            else:
                lines.append(pad + "- " + _yaml_scalar(item))
        return lines
    return [pad + _yaml_scalar(value)]


def serialize_yaml(records: Any) -> str:
    """Сериализует словари/списки в YAML без внешних зависимостей."""
    return "\n".join(_yaml_lines(records)) + "\n"


def export_records(records: list[dict[str, Any]], out_dir: str | Path) -> dict[str, Path]:
    """Создаёт папку out и записывает четыре файла экспорта."""
    output = Path(out_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    payloads = {
        "data.json": serialize_json(records),
        "data.csv": serialize_csv(records),
        "data.xml": serialize_xml(records),
        "data.yaml": serialize_yaml(records),
    }
    paths: dict[str, Path] = {}
    for filename, content in payloads.items():
        path = output / filename
        encoding = "utf-8-sig" if filename == "data.csv" else "utf-8"
        path.write_text(content, encoding=encoding, newline="")
        paths[filename] = path
    return paths


def export_orders(db_path: str | Path, out_dir: str | Path) -> tuple[int, dict[str, Path]]:
    """Читает все заказы из SQLite и экспортирует связанные данные."""
    database = Path(db_path).expanduser().resolve()
    if not database.is_file():
        raise FileNotFoundError(
            f"База данных не найдена: {database}. Сначала инициализируйте проектную БД."
        )
    connection = sqlite3.connect(str(database), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        records = load_orders(connection)
    except sqlite3.Error as exc:
        raise RuntimeError(
            "Не удалось прочитать заказы. Проверьте, что в базе есть таблицы "
            "orders, customers, order_items, products, order_status_history и employees. "
            f"Ошибка SQLite: {exc}"
        ) from exc
    finally:
        connection.close()
    return len(records), export_records(records, out_dir)
