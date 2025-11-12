from dataclasses import dataclass

@dataclass
class User:
    id: int
    name: str
    age: int
    bio: str
    photo: str
    active: bool = True

@dataclass
class Like:
    from_id: int
    to_id: int

@dataclass
class Match:
    a_id: int
    b_id: int

@dataclass
class Complaint:
    from_id: int
    to_id: int
    text: str