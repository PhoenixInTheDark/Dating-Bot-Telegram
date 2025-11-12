import os
from dotenv import load_dotenv
from aiogram_layer.handlers import start
from aiogram import Bot, Dispatcher
import logging
import asyncio

load_dotenv()
BOT_token = os.getenv("BOT_TOKEN")
logging.basicConfig(level=logging.INFO)
dp = Dispatcher()


async def main():
    dp.include_router(start.router)
    bot = Bot(token=BOT_token)
    await dp.start_polling(bot)


if __name__ == '__main__':
    asyncio.run(main())