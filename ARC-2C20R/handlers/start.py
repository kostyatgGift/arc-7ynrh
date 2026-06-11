from telebot.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from database import Database
from localization import get_text
from config import REQUIRED_CHANNELS, BOT_NAME

def register_start_handlers(bot):
    db = Database()
    
    @bot.message_handler(commands=['start'])
    def start_cmd(message: Message):
        user = message.from_user
        args = message.text.split()
        
        # Проверка реферальной ссылки
        referrer_id = None
        if len(args) > 1 and args[1].startswith('ref_'):
            try:
                referrer_id = int(args[1].replace('ref_', ''))
                if referrer_id == user.id:
                    referrer_id = None
            except:
                referrer_id = None
        
        # Проверяем существование пользователя
        existing_user = db.get_user(user.id)
        
        if not existing_user:
            # Новый пользователь - показываем выбор языка
            markup = InlineKeyboardMarkup(row_width=2)
            markup.add(
                InlineKeyboardButton("🇷🇺 Русский", callback_data=f"lang_ru_{referrer_id if referrer_id else 0}"),
                InlineKeyboardButton("🇺🇦 Українська", callback_data=f"lang_uk_{referrer_id if referrer_id else 0}")
            )
            
            channels_text = "\n".join([f"• {ch}" for ch in REQUIRED_CHANNELS])
            welcome_text = get_text("welcome", "ru", bot_name=BOT_NAME, channels=channels_text)
            
            bot.send_message(message.chat.id, welcome_text, reply_markup=markup)
        else:
            # Существующий пользователь
            lang = existing_user.get('language', 'ru')
            
            # Проверка подписки на каналы
            if not check_subscription(bot, user.id):
                show_subscription_required(bot, message.chat.id, lang)
            else:
                show_main_menu(bot, message.chat.id, user.id, lang)
    
    @bot.callback_query_handler(func=lambda c: c.data.startswith('lang_'))
    def select_language(call: CallbackQuery):
        parts = call.data.split('_')
        lang = parts[1]
        referrer_id = int(parts[2]) if len(parts) > 2 and parts[2] != '0' else None
        
        user = call.from_user
        
        # Создаём пользователя с выбранным языком
        db.add_user(user.id, user.username or '', user.first_name or '', lang, referrer_id)
        
        bot.answer_callback_query(call.id, get_text("language_selected", lang))
        bot.delete_message(call.message.chat.id, call.message.message_id)
        
        # Проверка подписки
        if not check_subscription(bot, user.id):
            show_subscription_required(bot, call.message.chat.id, lang)
        else:
            show_main_menu(bot, call.message.chat.id, user.id, lang)
    
    @bot.callback_query_handler(func=lambda c: c.data == 'check_subscription')
    def check_sub_callback(call: CallbackQuery):
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        if check_subscription(bot, call.from_user.id):
            bot.answer_callback_query(call.id, get_text("subscription_verified", lang))
            bot.delete_message(call.message.chat.id, call.message.message_id)
            show_main_menu(bot, call.message.chat.id, call.from_user.id, lang)
        else:
            bot.answer_callback_query(call.id, "❌ Подпишись на все каналы!", show_alert=True)
    
    @bot.message_handler(func=lambda m: m.text in ["🏠 Меню", "🏠 Меню", "📊 Меню"])
    def back_to_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        show_main_menu(bot, message.chat.id, message.from_user.id, lang)
    
    @bot.message_handler(func=lambda m: m.text in ["💬 Поддержка", "💬 Підтримка"])
    def support_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        support = db.get_setting('support_username') or 'support'
        text = get_text("support", lang, support=support)
        bot.send_message(message.chat.id, text, parse_mode='Markdown')
    
    @bot.message_handler(func=lambda m: m.text in ["📚 Документы боте", "📚 Документи бота"])
    def documents_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        text = get_text("documents", lang)
        bot.send_message(message.chat.id, text, parse_mode='Markdown')

def check_subscription(bot, user_id: int) -> bool:
    """Проверка подписки на обязательные каналы"""
    for channel in REQUIRED_CHANNELS:
        try:
            member = bot.get_chat_member(channel, user_id)
            if member.status not in ['member', 'administrator', 'creator']:
                return False
        except:
            return False
    return True

def show_subscription_required(bot, chat_id: int, lang: str):
    """Показать экран с требованием подписки"""
    channels_buttons = []
    for i, channel in enumerate(REQUIRED_CHANNELS, 1):
        channel_name = channel.replace('@', '')
        channels_buttons.append([InlineKeyboardButton(f"✉️ {channel}", url=f"https://t.me/{channel_name}")])
    
    markup = InlineKeyboardMarkup(channels_buttons)
    markup.add(InlineKeyboardButton("✅ Проверить подписку" if lang == 'ru' else "✅ Перевірити підписку", callback_data="check_subscription"))
    
    channels_text = "\n".join([f"• {ch}" for ch in REQUIRED_CHANNELS])
    text = get_text("not_subscribed", lang, channels=channels_text)
    
    bot.send_message(chat_id, text, reply_markup=markup)

def show_main_menu(bot, chat_id: int, user_id: int, lang: str):
    """Показать главное меню"""
    db = Database()
    user = db.get_user(user_id)
    
    if not user:
        return
    
    # Клавиатура
    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    
    if lang == 'ru':
        markup.add(
            KeyboardButton("🔍 Поиск"),
            KeyboardButton("👤 Профиль")
        )
        markup.add(
            KeyboardButton("💎 Магазин"),
            KeyboardButton("🔗 Рефералы")
        )
        markup.add(
            KeyboardButton("📚 Документы боте"),
            KeyboardButton("💬 Поддержка")
        )
    else:
        markup.add(
            KeyboardButton("🔍 Пошук"),
            KeyboardButton("👤 Профіль")
        )
        markup.add(
            KeyboardButton("💎 Магазин"),
            KeyboardButton("🔗 Реферали")
        )
        markup.add(
            KeyboardButton("📚 Документи бота"),
            KeyboardButton("💬 Підтримка")
        )
    
    # Информация для меню
    searches = db.get_search_stats(user_id)['total']
    limit = db.get_checks_limit(user_id)
    limit_text = "♾" if limit >= 999999 else str(limit)
    balance = user.get('balance', 0.0)
    
    text = get_text("main_menu", lang, searches=searches, limit=limit_text, balance=balance)
    
    # Отправляем баннер главного меню
    try:
        import os
        photo_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'main_menu.jpg')
        with open(photo_path, 'rb') as photo:
            bot.send_photo(chat_id, photo, caption=text, reply_markup=markup, parse_mode='Markdown')
    except Exception as e:
        print(f"Photo error: {e}")
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
