from dataclasses import dataclass, field

@dataclass(slots=True)
class User:
    user_id: int
    login: str
    role: str
    created_at: str
    password_hash: str = field(repr=False, default="")

    @classmethod
    def from_row(cls, row):
        return cls(**dict(row))
