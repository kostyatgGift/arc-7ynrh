from telebot.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from database import Database
from localization import get_text
from datetime import datetime

def register_profile_handlers(bot):
    db = Database()
    
    @bot.message_handler(func=lambda m: m.text in ["👤 Профиль", "👤 Профіль"])
    def profile_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        show_profile(bot, message.chat.id, message.from_user.id, lang)
    
    def show_profile(bot, chat_id: int, user_id: int, lang: str):
        """Показать профиль пользователя"""
        user = db.get_user(user_id)
        
        if not user:
            bot.send_message(chat_id, "❌ Пользователь не найден")
            return
        
        # Статус Premium
        is_premium = db.is_premium(user_id)
        if is_premium:
            status = "💎 Premium" if lang == 'ru' else "💎 Premium"
            premium_until_str = user.get('premium_until', '')
            try:
                premium_until = datetime.fromisoformat(premium_until_str)
                premium_until_text = premium_until.strftime('%d.%m.%Y')
            except:
                premium_until_text = "-"
        else:
            status = "🆓 Free" if lang == 'ru' else "🆓 Free"
            premium_until_text = "-"
        
        # Лимиты
        limit = db.get_checks_limit(user_id)
        limit_text = "♾" if limit >= 999999 else str(limit)
        checks_today = user.get('checks_today', 0)
        
        # Баланс
        balance = user.get('balance', 0.0)
        
        # Рефералы
        referrals = user.get('referrals_count', 0)
        
        # Статистика поиска
        search_stats = db.get_search_stats(user_id)
        total_searches = search_stats['total']
        found = search_stats['found']
        
        # Дата регистрации
        registered = user.get('registered_at', '')[:10]
        
        text = get_text("profile", lang,
                       user_id=user_id,
                       name=user.get('first_name', 'Пользователь'),
                       status=status,
                       premium_until=premium_until_text,
                       checks_today=checks_today,
                       limit=limit_text,
                       balance=balance,
                       referrals=referrals,
                       total_searches=total_searches,
                       found=found,
                       registered=registered)
        
        # Кнопки
        markup = InlineKeyboardMarkup(row_width=1)
        
        if not is_premium:
            markup.add(InlineKeyboardButton("💎 Купить Premium" if lang == 'ru' else "💎 Купити Premium", callback_data="go_shop"))
        
        markup.add(InlineKeyboardButton("🔗 Реферальная программа" if lang == 'ru' else "🔗 Реферальна програма", callback_data="go_referral"))
        markup.add(InlineKeyboardButton("◀️ Меню" if lang == 'ru' else "◀️ Меню", callback_data="back_menu"))
        
        # Отправляем баннер профиля
        try:
            import os
            photo_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'profile.jpg')
            with open(photo_path, 'rb') as photo:
                bot.send_photo(chat_id, photo, caption=text, reply_markup=markup, parse_mode='Markdown')
        except Exception as e:
            print(f"Photo error: {e}")
            bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data == 'go_shop')
    def go_shop(call: CallbackQuery):
        from handlers.premium import show_shop
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_shop(bot, call.message.chat.id, call.from_user.id, lang)
    
    @bot.callback_query_handler(func=lambda c: c.data == 'go_referral')
    def go_referral(call: CallbackQuery):
        from handlers.referral import show_referral
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_referral(bot, call.message.chat.id, call.from_user.id, lang)
