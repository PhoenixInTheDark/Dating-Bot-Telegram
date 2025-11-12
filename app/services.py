from typing import Optional
from dataclasses import asdict
from .entities import User, Complaint, Like
from .erorrs import AppError
from . import dal_sqlalchemy as dal

# === 1. Регистрация / вход ===
def start_or_register(user_id: int) -> tuple[User, bool]:
    """Если пользователя нет в БД — создаём, иначе возвращаем существующего."""
    u = dal.users_get(user_id)
    created = False
    if not u:
        u = User(id=user_id, name="", age=18, bio="", photo="", active=True)
        dal.users_add(u)
        created = True
    return u, created


# === 2. Показ профиля ===
def show_profile(user_id: int) -> User:
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    return u


# === 3. Изменение описания ===
def update_bio(user_id: int, new_bio: str) -> User:
    new_bio = (new_bio or "").strip()
    if len(new_bio) > 300:
        raise AppError("Описание слишком длинное (до 300 символов)")
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.bio = new_bio
    dal.users_save(u)
    return u


# === 4. Изменение фото ===
def update_photo(user_id: int, new_photo: str) -> User:
    new_photo = (new_photo or "").strip()
    if not new_photo:
        raise AppError("Файл фото не задан")
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.photo = new_photo
    dal.users_save(u)
    return u


# === 5. Деактивация / Активация анкеты ===
def deactivate_profile(user_id: int) -> User:
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.active = False
    dal.users_save(u)
    return u

def activate_profile(user_id: int) -> User:
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.active = True
    dal.users_save(u)
    return u


# === 6. Сброс регистрации ===
def reset_profile(user_id: int) -> User:
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.name = ""
    u.age = 18
    u.bio = ""
    u.photo = ""
    u.active = True
    dal.users_save(u)
    return u


def browse_next_candidate(user_id: int):
    return dal.users_next_candidate(user_id)


def like_user(from_id: int, to_id: int) -> dict:
    if from_id == to_id:
        raise AppError("Нельзя лайкать себя")
    dal.likes_add(Like(from_id=from_id, to_id=to_id))
    if dal.likes_exists(to_id, from_id):
        dal.matches_create(from_id, to_id)
        return {"matched": True}
    return {"matched": False}
def dislike_user(from_id: int, to_id: int):
    # Можно просто записать, чтобы не показывать больше этого кандидата
    dal.likes_remove(from_id, to_id)

# === 9. Жалоба ===
def report_user(from_id: int, to_id: int, text: str) -> Complaint:
    text = (text or "").strip()
    if not text:
        raise AppError("Текст жалобы пуст")
    comp = Complaint(from_id=from_id, to_id=to_id, text=text)
    dal.complaints_add(comp)
    return comp


# --- обновление профиля ---
def update_name(user_id: int, new_name: str):
    name = (new_name or "").strip()
    if not (1 <= len(name) <= 50):
        raise AppError("Имя должно быть 1–50 символов")
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.name = name
    dal.users_save(u)
    return u

def update_age(user_id: int, raw_age: str | int):
    try:
        age = int(raw_age)
    except Exception:
        raise AppError("Возраст должен быть числом")
    if not (18 <= age <= 99):
        raise AppError("Возраст допустим от 18 до 99")
    u = dal.users_get(user_id)
    if not u:
        raise AppError("Пользователь не найден")
    u.age = age
    dal.users_save(u)
    return u