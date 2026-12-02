from dataclasses import dataclass

@dataclass(slots=True)
class Employee:
    employee_id: int
    user_id: int
    full_name: str
    position: str
    is_active: int

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
