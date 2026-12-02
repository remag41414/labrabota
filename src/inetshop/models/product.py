from dataclasses import dataclass

@dataclass(slots=True)
class Product:
    product_id: int
    name: str
    description: str | None
    price: float
    stock_quantity: int
    is_active: int

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
