from dataclasses import dataclass

@dataclass(slots=True)
class OrderItem:
    order_item_id: int
    order_id: int
    product_id: int
    quantity: int
    unit_price: float

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
