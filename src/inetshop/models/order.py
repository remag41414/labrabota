from dataclasses import dataclass

@dataclass(slots=True)
class Order:
    order_id: int
    customer_id: int
    created_at: str
    status: str
    total_amount: float
    payment_method: str
    delivery_method: str
    delivery_address: str

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
