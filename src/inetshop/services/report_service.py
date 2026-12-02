from __future__ import annotations

import csv
import json
from pathlib import Path

from inetshop.lr4.repositories import OrderRepository, OrderItemRepository, CustomerRepository

class ReportService:
    def __init__(self):
        self.orders = OrderRepository()
        self.items = OrderItemRepository()
        self.customers = CustomerRepository()

    def sales_summary(self) -> dict:
        orders = self.orders.get_all()
        delivered = [o for o in orders if o.status == "Доставлен"]
        return {
            "orders_total": len(orders),
            "orders_delivered": len(delivered),
            "orders_cancelled": sum(o.status == "Отменён" for o in orders),
            "revenue_delivered": round(sum(o.total_amount for o in delivered), 2),
        }

    def export_orders_csv(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["order_id", "customer_id", "created_at", "status", "total_amount", "payment_method", "delivery_method", "delivery_address"])
            for o in self.orders.get_all():
                writer.writerow([o.order_id, o.customer_id, o.created_at, o.status, o.total_amount, o.payment_method, o.delivery_method, o.delivery_address])
        return target

    def export_orders_json(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = []
        for o in self.orders.get_all():
            customer = self.customers.get_by_id(o.customer_id)
            data.append({
                "order_id": o.order_id, "customer_id": o.customer_id,
                "customer_name": customer.full_name if customer else None,
                "created_at": o.created_at, "status": o.status,
                "total_amount": o.total_amount, "payment_method": o.payment_method,
                "delivery_method": o.delivery_method, "delivery_address": o.delivery_address,
                "items": [
                    {"product_id": i.product_id, "quantity": i.quantity, "unit_price": i.unit_price}
                    for i in self.items.get_by_order(o.order_id)
                ],
            })
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return target
