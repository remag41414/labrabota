from dataclasses import dataclass

@dataclass(slots=True)
class Customer:
    customer_id: int
    user_id: int
    full_name: str
    phone: str
    email: str
    delivery_address: str

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
