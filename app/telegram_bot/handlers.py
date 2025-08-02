# handlers.py

"""
Обработчик событий, поступающих от бота
"""
import aiohttp
import os
import logging

from aiogram import Router, F
from aiogram.types import Message, FSInputFile, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.types import Document, ReplyKeyboardMarkup, KeyboardButton

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


API_BASE_URL = os.getenv("TELEGRAM_BOT_API")
router = Router()

@router.message(F.text == "/start")
async def start_handler(msg: Message):
    await msg.answer("Привет! Это бот для генерации упражнений. " \
    "Отправь /login, чтобы войти с помощью номера телефона или " \
    "перейди на сайт для регистрации")

@router.message(F.text == "/login")
async def login_handler(msg: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Отправить номер", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await msg.answer("Для входа отправьте свой номер телефона", reply_markup=kb)


@router.message(F.contact)
async def phone_login(msg: Message):
    phone = msg.contact.phone_number
    chat_id = msg.from_user.id

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_BASE_URL}/telegram/login_by_phone", data={"phone_number": phone}) as resp:
            if resp.status == 200:
                data = await resp.json()
                user_id = data["user_id"]

                # Зарегистрировать TelegramUser
                await session.post(f"{API_BASE_URL}/telegram/bind_chat", data={
                    "chat_id": chat_id,
                    "user_id": user_id
                })

                await msg.answer("Авторизация прошла успешно!")
            else:
                await msg.answer("Ошибка авторизации.")

async def get_token(chat_id: int) -> str:
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{API_BASE_URL}/telegram/token", params={"chat_id": chat_id}) as resp:
            if resp.status == 200:
                json = await resp.json()
                return json["access_token"]
            raise Exception("Не удалось получить токен")

@router.message(F.text == "/balance")
async def get_balance(msg: Message):
    token = await get_token(msg.from_user.id)
    logger.info(f"Token for chat_id {msg.from_user.id}: {token}")
    logger.info(f"Headers for /view_balance: Authorization: Bearer {token}")
    if not token:
        await msg.answer("Сначала авторизуйтесь с помощью /login")
        return
    headers = {"Authorization": f"Bearer {token}"}
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{API_BASE_URL}/view_balance", headers=headers) as resp:
            text = await resp.text()
            await msg.answer(f"Баланс: {text}")

@router.message(F.document)
async def handle_file(msg: Message):
    document = msg.document
    if document.mime_type != "text/plain":
        await msg.answer("Пожалуйста, отправьте .txt файл")
        return

    token = await get_token(msg.from_user.id)
    if not token:
        await msg.answer("Сначала авторизуйтесь с помощью /login")
        return

    content = await msg.bot.download(document)  # ← исправлено
    headers = {"Authorization": f"Bearer {token}"}
    data = aiohttp.FormData()
    data.add_field("file", content, filename="text.txt", content_type="text/plain")

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_BASE_URL}/generate_exercises/", headers=headers, data=data) as resp:
            if resp.status == 200:
                result = await resp.json()
                exercises = "\n\n".join(result["exercises"])
                await msg.answer(f"Упражнения:\n{exercises}")
            else:
                await msg.answer("Ошибка при генерации.")

@router.message(F.text.startswith("/add_credits"))
async def add_credits(msg: Message):
    token = await get_token(msg.from_user.id)
    if not token:
        await msg.answer("Сначала авторизуйтесь с помощью /login")
        return

    try:
        amount = int(msg.text.split()[1])
    except (IndexError, ValueError):
        await msg.answer("Пример: /add_credits 50")
        return

    headers = {"Authorization": f"Bearer {token}"}
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{API_BASE_URL}/balance/add_credits", headers=headers, data={"amount": amount}) as resp:
            if resp.status == 200:
                await msg.answer("Кредиты добавлены.")
            else:
                text = await resp.text()
                logger.warning(f"Ошибка при добавлении кредитов: {resp.status} — {text}")
                await msg.answer(f"Ошибка при добавлении: {resp.status}\n{text}")

@router.message(F.text == "/exercise_history")
async def history(msg: Message):
    token = await get_token(msg.from_user.id)
    if not token:
        await msg.answer("Сначала авторизуйтесь с помощью /login")
        return
    headers = {"Authorization": f"Bearer {token}"}
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{API_BASE_URL}/history/exercises_history", headers=headers) as resp:
            if resp.status == 200:
                data = await resp.json()
                text = "\n".join(e["content"] for e in data)
                await msg.answer(f"История:\n{text or 'Пусто'}")
            else:
                await msg.answer("Ошибка при получении истории.")
