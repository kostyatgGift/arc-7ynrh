import telebot
from telebot import types
import logging
import os
import asyncio

from config import BOT_TOKEN, BOT_NAME, ADMIN_IDS
from database import Database
from checker import UsernameChecker

# Импортируем хендлеры
from handlers.start import register_start_handlers
from handlers.search import register_search_handlers
from handlers.premium import register_premium_handlers
from handlers.profile import register_profile_handlers
from handlers.referral import register_referral_handlers
from handlers.admin import register_admin_handlers

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Создаём экземпляр бота
bot = telebot.TeleBot(BOT_TOKEN, parse_mode='Markdown')
bot.bot_name = BOT_NAME

# Инициализация базы данных
db = Database()
logger.info("Database initialized")

# Создаём чекер
checker = UsernameChecker()
logger.info("Checker initialized")

# Регистрируем все хендлеры
register_start_handlers(bot)
register_search_handlers(bot)
register_premium_handlers(bot)
register_profile_handlers(bot)
register_referral_handlers(bot)
register_admin_handlers(bot)

# Устанавливаем ссылку на checker в модуль search
import handlers.search
handlers.search.checker = checker

# Хендлер для документов
@bot.message_handler(func=lambda m: m.text in ["📚 Документы боте", "📚 Документи бота"])
def documents_handler(message: types.Message):
    from localization import get_text
    user = db.get_user(message.from_user.id)
    lang = user.get('language', 'ru') if user else 'ru'
    
    text = get_text("documents", lang)
    bot.send_message(message.chat.id, text)

# Хендлер для поддержки
@bot.message_handler(func=lambda m: m.text in ["💬 Поддержка", "💬 Підтримка"])
def support_handler(message: types.Message):
    from localization import get_text
    from config import SUPPORT_USERNAME
    
    user = db.get_user(message.from_user.id)
    lang = user.get('language', 'ru') if user else 'ru'
    
    text = get_text("support", lang, support=SUPPORT_USERNAME)
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(
        f"✉️ Написать @{SUPPORT_USERNAME}",
        url=f"https://t.me/{SUPPORT_USERNAME}"
    ))
    
    bot.send_message(message.chat.id, text, reply_markup=markup)

# Обработчик неизвестных команд
@bot.message_handler(func=lambda m: True)
def handle_unknown(message: types.Message):
    if message.text and not message.text.startswith('/'):
        return
    
    user = db.get_user(message.from_user.id)
    if user:
        lang = user.get('language', 'ru')
        text = "Используй кнопки меню или /start" if lang == 'ru' else "Використовуй кнопки меню або /start"
        bot.reply_to(message, text)

if __name__ == '__main__':
    logger.info(f"Starting {BOT_NAME}...")
    print(f"✅ Бот {BOT_NAME} запущен!")
    print(f"👤 Админы: {ADMIN_IDS}")
    print("♻️ Polling...")
    
    try:
        bot.infinity_polling(timeout=60, long_polling_timeout=60)
    except KeyboardInterrupt:
        print("\n❌ Бот остановлен")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        print(f"❌ Критическая ошибка: {e}")
