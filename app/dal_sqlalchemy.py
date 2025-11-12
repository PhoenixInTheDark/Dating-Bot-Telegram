from __future__ import annotations
from typing import Optional, Iterable, List, Tuple

# --- dataclass-entities (из твоего app/entities.py) ---
from .entities import User, Complaint, Like

# ==================== SQLAlchemy setup ====================
from sqlalchemy import (
    create_engine, Integer, String, Boolean, Text, UniqueConstraint,
    ForeignKey, select, delete, and_, or_, exists
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session

ENGINE_URL = "sqlite+pysqlite:///./dating.sqlite3"
engine = create_engine(ENGINE_URL, echo=False, future=True)

def new_session() -> Session:
    return Session(engine, future=True)

class Base(DeclarativeBase):
    pass

# ==================== ORM-модели ====================
class UserRow(Base):
    __tablename__ = "users"
    id: Mapped[int]       = mapped_column(Integer, primary_key=True)
    name: Mapped[str]     = mapped_column(String(200), default="", nullable=False)
    age: Mapped[int]      = mapped_column(Integer, default=18, nullable=False)
    bio: Mapped[str]      = mapped_column(Text, default="", nullable=False)
    photo: Mapped[str]    = mapped_column(String(500), default="", nullable=False)
    active: Mapped[bool]  = mapped_column(Boolean, default=True, nullable=False)

class LikeRow(Base):
    __tablename__ = "likes"
    from_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    to_id:   Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)

class MatchRow(Base):
    __tablename__ = "matches"
    a_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    b_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    __table_args__ = (UniqueConstraint("a_id", "b_id", name="uq_match_pair"),)

class ComplaintRow(Base):
    __tablename__ = "complaints"
    id:        Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    from_id:   Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    to_id:     Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    text:      Mapped[str] = mapped_column(Text, nullable=False)

def create_all() -> None:
    Base.metadata.create_all(engine)

# ==================== mappers (Row <-> Entity) ====================
def _row_to_user(r: UserRow) -> User:
    return User(id=r.id, name=r.name, age=r.age, bio=r.bio, photo=r.photo, active=r.active)

# ==================== USERS ====================
def users_get(user_id: int) -> Optional[User]:
    with new_session() as s:
        row = s.get(UserRow, user_id)
        return _row_to_user(row) if row else None

def users_add(user: User) -> None:
    with new_session() as s:
        s.add(UserRow(
            id=user.id, name=user.name, age=user.age,
            bio=user.bio, photo=user.photo, active=user.active
        ))
        s.commit()

def users_save(user: User) -> None:
    with new_session() as s:
        s.merge(UserRow(
            id=user.id, name=user.name, age=user.age,
            bio=user.bio, photo=user.photo, active=user.active
        ))
        s.commit()

def users_list_active(limit: int = 200) -> Iterable[User]:
    with new_session() as s:
        stmt = select(UserRow).where(UserRow.active.is_(True)).limit(limit)
        rows: List[UserRow] = list(s.scalars(stmt))
        return [_row_to_user(r) for r in rows]

def users_next_candidate(viewer_id: int) -> Optional[User]:
    """
    Первый активный кандидат, который:
      - не viewer сам,
      - ещё НЕ лайкнут viewer'ом.
    """
    with new_session() as s:
        liked_subq = select(LikeRow.to_id).where(LikeRow.from_id == viewer_id)
        stmt = (
            select(UserRow)
            .where(
                and_(
                    UserRow.active.is_(True),
                    UserRow.id != viewer_id,
                    ~UserRow.id.in_(liked_subq)
                )
            )
            .limit(1)
        )
        row = s.scalars(stmt).first()
        return _row_to_user(row) if row else None

# ==================== LIKES ====================
def likes_add(like: Like) -> None:
    """Добавляем лайк, если ещё не было."""
    with new_session() as s:
        exists_stmt = select(LikeRow).where(
            and_(LikeRow.from_id == like.from_id, LikeRow.to_id == like.to_id)
        ).limit(1)
        if s.scalars(exists_stmt).first() is None:
            s.add(LikeRow(from_id=like.from_id, to_id=like.to_id))
            s.commit()

def likes_remove(from_id: int, to_id: int) -> None:
    with new_session() as s:
        s.execute(delete(LikeRow).where(
            and_(LikeRow.from_id == from_id, LikeRow.to_id == to_id)
        ))
        s.commit()

def likes_exists(a_id: int, b_id: int) -> bool:
    with new_session() as s:
        q = select(LikeRow).where(and_(LikeRow.from_id == a_id, LikeRow.to_id == b_id)).limit(1)
        return s.scalars(q).first() is not None

def likes_has_mutual(a: int, b: int) -> bool:
    with new_session() as s:
        q1 = select(LikeRow).where(and_(LikeRow.from_id == a, LikeRow.to_id == b)).limit(1)
        q2 = select(LikeRow).where(and_(LikeRow.from_id == b, LikeRow.to_id == a)).limit(1)
        return (s.scalars(q1).first() is not None) and (s.scalars(q2).first() is not None)

# ==================== MATCHES ====================
def _norm_pair(a: int, b: int) -> Tuple[int, int]:
    return (a, b) if a < b else (b, a)

def matches_exists(a: int, b: int) -> bool:
    x, y = _norm_pair(a, b)
    with new_session() as s:
        q = select(MatchRow).where(and_(MatchRow.a_id == x, MatchRow.b_id == y)).limit(1)
        return s.scalars(q).first() is not None

def matches_create(a: int, b: int) -> Tuple[int, int]:
    """Создаёт матч (нормализованная пара), если его ещё нет, и возвращает (min,max)."""
    x, y = _norm_pair(a, b)
    with new_session() as s:
        if not matches_exists(x, y):
            s.merge(MatchRow(a_id=x, b_id=y))
            s.commit()
        return (x, y)

# ==================== COMPLAINTS ====================
def complaints_add(complaint: Complaint) -> int:
    with new_session() as s:
        row = ComplaintRow(from_id=complaint.from_id, to_id=complaint.to_id, text=complaint.text)
        s.add(row)
        s.commit()
        return row.id

# ==================== exports ====================
__all__ = [
    "ENGINE_URL", "engine", "create_all",
    "users_get", "users_add", "users_save", "users_list_active", "users_next_candidate",
    "likes_add", "likes_remove", "likes_exists", "likes_has_mutual",
    "matches_exists", "matches_create",
    "complaints_add",
]