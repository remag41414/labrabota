from dataclasses import dataclass

@dataclass(slots=True)
class OrderStatusHistory:
    history_id: int
    order_id: int
    old_status: str | None
    new_status: str
    changed_at: str
    employee_id: int | None
    comment: str | None

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
