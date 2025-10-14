
import os
import asyncio
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters import CommandStart

BOT_TOKEN = os.getenv("BOT_TOKEN")
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID", "0"))

if not BOT_TOKEN or TARGET_CHAT_ID == 0:
    raise RuntimeError("Set BOT_TOKEN and TARGET_CHAT_ID environment variables.")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
rt = Router()
dp.include_router(rt)

BRAND = "Аист-Вет"
BRANCHES = [
    "ул. Твардовского, д. 12к1 — м. Строгино",
    "ул. Чистяковой, д. 8, Одинцово — ж/д станция Сколково",
    "ул. Липовый Парк, д. 7к1, пос. Коммунарка — м. Потапово",
    "ул. Эдварда Грига, д. 17, ЖК Скандинавия — м. Потапово",
    "ул. Александры Монаховой, д. 109к5 — м. Бунинская аллея",
    "ул. Крымская, д. 21к1, р.п. Боброво",
    "ЖК Бутово Парк, д. 7, р.п. Бутово — м. Дмитрия Донского",
    "Рассмотрю любой филиал",
]

state = {}

def start_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="Ветеринарный врач", callback_data="role:doctor")
    kb.button(text="Ассистент / фельдшер", callback_data="role:assistant")
    kb.button(text="Без опыта, хочу обучаться", callback_data="role:trainee")
    kb.adjust(1)
    return kb.as_markup()

def exp_kb():
    kb = InlineKeyboardBuilder()
    for x in ["Нет", "До 1 года", "1–3 года", "3+ лет"]:
        kb.button(text=x, callback_data=f"exp:{x}")
    kb.adjust(2)
    return kb.as_markup()

def branch_kb():
    kb = InlineKeyboardBuilder()
    for b in BRANCHES:
        kb.button(text=b, callback_data=f"branch:{b}")
    kb.adjust(1)
    return kb.as_markup()

def start_date_kb():
    kb = InlineKeyboardBuilder()
    for x in ["Срочно", "В течение месяца", "Рассмотрю предложение"]:
        kb.button(text=x, callback_data=f"start:{x}")
    kb.adjust(1)
    return kb.as_markup()

@rt.message(CommandStart())
async def on_start(m: Message):
    user_id = m.from_user.id
    state[user_id] = {
        "role": None, "name": None, "phone": None,
        "exp": None, "branch": None, "start": None,
        "tg_username": m.from_user.username
    }
    text = (
        f"Привет! Это {BRAND}. Заполним короткую анкету и забирай подарок 🎁\n\n"
        "Кем вы хотите работать?"
    )
    await m.answer(text, reply_markup=start_kb())

@rt.callback_query(F.data.startswith("role:"))
async def on_role(c: CallbackQuery):
    user_id = c.from_user.id
    role = c.data.split(":", 1)[1]
    state.setdefault(user_id, {})["role"] = role
    await c.message.edit_text("Введите, пожалуйста, ваше *имя и фамилию*:", parse_mode="Markdown")
    await c.answer()

@rt.message(F.text & ~F.via_bot)
async def on_text(m: Message):
    user_id = m.from_user.id
    s = state.get(user_id)
    if not s:
        await on_start(m)
        return

    if s.get("name") is None:
        s["name"] = m.text.strip()
        kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="Отправить номер", request_contact=True)]],
            resize_keyboard=True, one_time_keyboard=True
        )
        await m.answer("Отправьте, пожалуйста, номер телефона (кнопкой ниже):", reply_markup=kb)
        return

    await m.answer("Пожалуйста, отправьте номер телефона кнопкой «Отправить номер».")
    return

@rt.message(F.contact)
async def on_contact(m: Message):
    user_id = m.from_user.id
    s = state.get(user_id)
    if not s:
        await on_start(m)
        return
    s["phone"] = m.contact.phone_number
    await m.answer("Опыт работы?", reply_markup=ReplyKeyboardRemove())
    await m.answer("Выберите вариант:", reply_markup=exp_kb())

@rt.callback_query(F.data.startswith("exp:"))
async def on_exp(c: CallbackQuery):
    user_id = c.from_user.id
    s = state.setdefault(user_id, {})
    s["exp"] = c.data.split(":", 1)[1]
    await c.message.edit_text("Выберите предпочитаемый филиал:")
    await c.message.answer("Филиалы:", reply_markup=branch_kb())
    await c.answer()

@rt.callback_query(F.data.startswith("branch:"))
async def on_branch(c: CallbackQuery):
    user_id = c.from_user.id
    s = state.setdefault(user_id, {})
    s["branch"] = c.data.split(":", 1)[1]
    await c.message.edit_text("Когда готовы выйти на работу?")
    await c.message.answer("Выберите вариант:", reply_markup=start_date_kb())
    await c.answer()

@rt.callback_query(F.data.startswith("start:"))
async def on_start_date(c: CallbackQuery):
    user_id = c.from_user.id
    s = state.setdefault(user_id, {})
    s["start"] = c.data.split(":", 1)[1]

    summary = (
        f"📋 Новая анкета ({BRAND})\n"
        f"— Роль: {s.get('role')}\n"
        f"— Имя: {s.get('name')}\n"
        f"— Телефон: {s.get('phone')}\n"
        f"— Опыт: {s.get('exp')}\n"
        f"— Филиал: {s.get('branch')}\n"
        f"— Готовность выйти: {s.get('start')}\n"
        f"— Telegram: @{s.get('tg_username') if s.get('tg_username') else 'нет'}\n"
        f"— User ID: {user_id}"
    )

    try:
        await bot.send_message(chat_id=TARGET_CHAT_ID, text=summary)
    except Exception as e:
        await c.message.answer(f"⚠️ Не удалось отправить анкету в канал. Передай этот текст HR вручную:\n\n{summary}")
    else:
        await c.message.edit_text(
            "Спасибо! Анкета отправлена HR. Подойдите к нашему стенду за подарком 🎁\n\n"
            "Если хотите — напишите свои вопросы здесь, мы ответим."
        )

    state.pop(user_id, None)
    await c.answer()

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
