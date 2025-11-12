from aiogram import Router, F, Bot
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, CallbackQuery, ReplyKeyboardMarkup, InlineKeyboardMarkup
)
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from app import dal_sqlalchemy as dal
from app import services as S
from app import erorrs as AppError

router = Router()

# ================== Клавиатуры ==================
def main_menu() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="1) Посмотреть профиль")
    kb.button(text="2) Изменить имя")
    kb.button(text="3) Изменить возраст")
    kb.button(text="4) Изменить описание")
    kb.button(text="5) Изменить фото")
    kb.button(text="6) Смотреть анкеты")
    kb.button(text="7) Не хочу больше никого искать")
    kb.button(text="8) Заполнить анкету заново")
    kb.adjust(2, 2, 2, 2)
    return kb.as_markup(resize_keyboard=True)

def deactivate_confirm_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Отключить анкету", callback_data="deact_yes")
    kb.button(text="Отмена", callback_data="deact_no")
    kb.adjust(2)
    return kb.as_markup()

def candidates_kb() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="👍 Лайк")
    kb.button(text="👎 Дизлайк")
    kb.button(text="🚩 Жалоба")
    kb.button(text="⬅️ Главное меню")
    kb.adjust(2, 2)
    return kb.as_markup(resize_keyboard=True)

# ================== FSM ==================
class UpdateNameFSM(StatesGroup):
    waiting_name = State()

class UpdateAgeFSM(StatesGroup):
    waiting_age = State()

class UpdateBioFSM(StatesGroup):
    waiting_bio = State()

class UpdatePhotoFSM(StatesGroup):
    waiting_photo = State()

class ComplaintFSM(StatesGroup):
    waiting_text = State()

class DiscoveryFSM(StatesGroup):
    browsing = State()

# ================== Хелперы ==================
def format_profile_caption(u) -> str:
    status = "активна ✅" if u.active else "отключена ⛔"
    bio = u.bio or "(пусто)"
    name = u.name or "(не задано)"
    return (
        f"🪪 Профиль #{u.id}\n"
        f"Имя: {name}\n"
        f"Возраст: {u.age}\n"
        f"Статус анкеты: {status}\n"
        f"О себе: {bio}"
    )

async def send_profile(message: Message, u) -> None:
    caption = format_profile_caption(u)
    if u.photo:
        await message.answer_photo(u.photo, caption=caption, reply_markup=main_menu())
    else:
        await message.answer(caption + "\n(Фото отсутствует)", reply_markup=main_menu())

async def show_next_candidate(message: Message, state: FSMContext, viewer_id: int):
    cand = S.browse_next_candidate(viewer_id)
    if not cand:
        await message.answer("Кандидаты закончились пока что 😕", reply_markup=main_menu())
        await state.clear()
        return
    await state.set_state(DiscoveryFSM.browsing)
    await state.update_data(current_candidate_id=cand.id)

    caption = (
        f"👤 Кандидат #{cand.id}\n"
        f"Имя: {cand.name or '(не задано)'}\n"
        f"Возраст: {cand.age}\n"
        f"О себе: {cand.bio or '(пусто)'}"
    )
    if cand.photo:
        await message.answer_photo(cand.photo, caption=caption, reply_markup=candidates_kb())
    else:
        await message.answer(caption + "\n(Фото отсутствует)", reply_markup=candidates_kb())

# ================== Хендлеры ==================
@router.message(CommandStart())
async def cmd_start(message: Message):
    dal.create_all()
    user_id = message.from_user.id
    u, created = S.start_or_register(user_id)
    hello = "Добро пожаловать! Аккаунт создан." if created else "С возвращением!"
    await message.answer(hello)
    await send_profile(message, u)

@router.message(F.text == "1) Посмотреть профиль")
async def show_me(message: Message):
    try:
        u = S.show_profile(message.from_user.id)
        await send_profile(message, u)
    except AppError as e:
        await message.answer(f"Ошибка: {e}", reply_markup=main_menu())

# ---- Имя ----
@router.message(F.text == "2) Изменить имя")
async def ask_name(message: Message, state: FSMContext):
    await state.set_state(UpdateNameFSM.waiting_name)
    await message.answer("Введи новое имя (1–50 символов):")

@router.message(UpdateNameFSM.waiting_name)
async def save_name(message: Message, state: FSMContext):
    try:
        text = (message.text or "").strip()
        u = S.update_name(message.from_user.id, text)
        await message.answer("Имя обновлено.")
        await send_profile(message, u)
        await state.clear()
    except AppError as e:
        await message.answer(f"Ошибка: {e}\nВведи имя ещё раз:")

# ---- Возраст ----
@router.message(F.text == "3) Изменить возраст")
async def ask_age(message: Message, state: FSMContext):
    await state.set_state(UpdateAgeFSM.waiting_age)
    await message.answer("Введи возраст (число 18–99):")

@router.message(UpdateAgeFSM.waiting_age)
async def save_age(message: Message, state: FSMContext):
    try:
        raw = (message.text or "").strip()
        u = S.update_age(message.from_user.id, raw)
        await message.answer("Возраст обновлён.")
        await send_profile(message, u)
        await state.clear()
    except AppError as e:
        await message.answer(f"Ошибка: {e}\nВведи возраст заново (число 18–99):")

# ---- Описание ----
@router.message(F.text == "4) Изменить описание")
async def ask_bio(message: Message, state: FSMContext):
    await state.set_state(UpdateBioFSM.waiting_bio)
    await message.answer("Введи новое описание (до 300 символов):")

@router.message(UpdateBioFSM.waiting_bio)
async def save_bio(message: Message, state: FSMContext):
    try:
        u = S.update_bio(message.from_user.id, message.text or "")
        await message.answer("Описание обновлено.")
        await send_profile(message, u)
        await state.clear()
    except AppError as e:
        await message.answer(f"Ошибка: {e}\nПопробуй ещё раз:")

# ---- Фото ----
@router.message(F.text == "5) Изменить фото")
async def ask_photo(message: Message, state: FSMContext):
    await state.set_state(UpdatePhotoFSM.waiting_photo)
    await message.answer("Пришли фото (как фото, не как файл). Я сохраню его в профиль.")

@router.message(UpdatePhotoFSM.waiting_photo, F.photo)
async def save_photo(message: Message, state: FSMContext):
    try:
        file_id = message.photo[-1].file_id
        u = S.update_photo(message.from_user.id, file_id)
        await message.answer("Фото обновлено.")
        await send_profile(message, u)
        await state.clear()
    except AppError as e:
        await message.answer(f"Ошибка: {e}\nПришли фото ещё раз:")

@router.message(UpdatePhotoFSM.waiting_photo)
async def photo_wrong(message: Message):
    await message.answer("Это не похоже на фото. Пришли изображение как фото.")

# ---- Деактивация ----
@router.message(F.text == "7) Не хочу больше никого искать")
async def confirm_deactivate(message: Message):
    await message.answer("Отключить анкету?", reply_markup=deactivate_confirm_kb())

@router.callback_query(F.data == "deact_yes")
async def do_deactivate(cb: CallbackQuery):
    try:
        u = S.deactivate_profile(cb.from_user.id)
        await cb.message.edit_text("Анкета отключена. Можешь активировать позже в меню.")
        await send_profile(cb.message, u)
    except AppError as e:
        await cb.message.answer(f"Ошибка: {e}", reply_markup=main_menu())
    await cb.answer()

@router.callback_query(F.data == "deact_no")
async def cancel_deactivate(cb: CallbackQuery):
    await cb.message.edit_text("Операция отменена.")
    await cb.message.answer("Главное меню:", reply_markup=main_menu())
    await cb.answer()

# ---- Сброс анкеты ----
@router.message(F.text == "8) Заполнить анкету заново")
async def reset_profile(message: Message):
    try:
        u = S.reset_profile(message.from_user.id)
        await message.answer("Анкета сброшена.")
        await send_profile(message, u)
    except AppError as e:
        await message.answer(f"Ошибка: {e}", reply_markup=main_menu())

# ---- Просмотр анкет ----
@router.message(F.text == "6) Смотреть анкеты")
async def browse(message: Message, state: FSMContext):
    await show_next_candidate(message, state, message.from_user.id)

# ---- Лайк с уведомлениями ----
@router.message(F.text == "👍 Лайк")
async def like(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    cand_id = data.get("current_candidate_id")
    if not cand_id:
        await message.answer("Нет выбранного кандидата.", reply_markup=main_menu())
        return

    liker_id = message.from_user.id

    # Был ли лайк до этого (чтобы не слать лишние уведомления)
    already_liked = dal.likes_exists(liker_id, cand_id)

    try:
        res = S.like_user(liker_id, cand_id)

        if res["matched"]:
            # Матч! — отправляем обоим взаимные контакты
            liker = S.show_profile(liker_id)
            target = S.show_profile(cand_id)
            try:
                await bot.send_message(
                    liker_id,
                    f"🎉 У вас МЭТЧ с {target.name or 'пользователем'}!\n"
                    f"Связаться: <a href=\"tg://user?id={target.id}\">открыть профиль</a>",
                    parse_mode="HTML",
                )
                await bot.send_message(
                    cand_id,
                    f"🎉 У вас МЭТЧ с {liker.name or 'пользователем'}!\n"
                    f"Связаться: <a href=\"tg://user?id={liker.id}\">открыть профиль</a>",
                    parse_mode="HTML",
                )
            except Exception:
                pass  # игнор, если нельзя доставить

            await message.answer("🎉 У вас взаимный лайк! Матч создан.")
        else:
            # Обычный лайк: уведомим того, кого лайкнули (только если это новый лайк)
            if not already_liked:
                liker = S.show_profile(liker_id)
                try:
                    await bot.send_message(
                        cand_id,
                        f"💘 Тебе поставили лайк от {liker.name or 'пользователя'}!\n"
                        f"Профиль: <a href=\"tg://user?id={liker.id}\">открыть</a>",
                        parse_mode="HTML",
                    )
                except Exception:
                    pass
            await message.answer("Лайк поставлен.")

        await show_next_candidate(message, state, liker_id)
    except AppError as e:
        await message.answer(f"Ошибка: {e}", reply_markup=main_menu())

@router.message(F.text == "👎 Дизлайк")
async def dislike(message: Message, state: FSMContext):
    data = await state.get_data()
    cand_id = data.get("current_candidate_id")
    if not cand_id:
        await message.answer("Нет выбранного кандидата.", reply_markup=main_menu())
        return
    S.dislike_user(message.from_user.id, cand_id)
    await message.answer("Дизлайк учтён.")
    await show_next_candidate(message, state, message.from_user.id)

@router.message(F.text == "🚩 Жалоба")
async def complaint_ask(message: Message, state: FSMContext):
    data = await state.get_data()
    cand_id = data.get("current_candidate_id")
    if not cand_id:
        await message.answer("Нет выбранного кандидата.", reply_markup=main_menu())
        return
    await state.set_state(ComplaintFSM.waiting_text)
    await message.answer("Опиши жалобу текстом:")

@router.message(ComplaintFSM.waiting_text)
async def complaint_save(message: Message, state: FSMContext):
    data = await state.get_data()
    cand_id = data.get("current_candidate_id")
    try:
        S.report_user(message.from_user.id, cand_id, message.text or "")
        await message.answer("Жалоба отправлена. Спасибо.")
        await show_next_candidate(message, state, message.from_user.id)
    except AppError as e:
        await message.answer(f"Ошибка: {e}\nОпиши жалобу текстом:")

# ---- Назад в меню ----
@router.message(F.text == "⬅️ Главное меню")
async def back_to_menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Главное меню:", reply_markup=main_menu())

# ---- Фоллбек ----
@router.message()
async def fallback(message: Message):
    await message.answer("Выбери пункт меню:", reply_markup=main_menu())