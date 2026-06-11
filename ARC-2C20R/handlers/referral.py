from telebot.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from database import Database
from localization import get_text
from config import REFERRAL_REWARDS

def register_referral_handlers(bot):
    db = Database()
    
    @bot.message_handler(func=lambda m: m.text in ["🔗 Рефералы", "🔗 Реферали"])
    def referral_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        show_referral(bot, message.chat.id, message.from_user.id, lang)
    
    def show_referral(bot, chat_id: int, user_id: int, lang: str):
        """Показать реферальную программу"""
        user = db.get_user(user_id)
        
        if not user:
            return
        
        referrals = user.get('referrals_count', 0)
        
        # Определяем следующий бонус
        next_bonus = None
        next_reward = None
        
        for threshold, reward in sorted(REFERRAL_REWARDS.items()):
            if referrals < threshold:
                next_bonus = threshold - referrals
                next_reward = reward
                break
        
        if next_bonus is None:
            next_bonus = 0
            next_reward = 0
        
        # Получаем username бота
        try:
            bot_info = bot.get_me()
            bot_username = bot_info.username
        except:
            bot_username = "DaggerUserBot"
        
        text = get_text("referral", lang,
                       bot_username=bot_username,
                       user_id=user_id,
                       referrals=referrals,
                       next_bonus=next_bonus,
                       next_reward=next_reward)
        
        # Кнопки
        markup = InlineKeyboardMarkup(row_width=1)
        
        ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
        markup.add(
            InlineKeyboardButton("🔗 Поделиться" if lang == 'ru' else "🔗 Поділитися", url=f"https://t.me/share/url?url={ref_link}")
        )
        markup.add(InlineKeyboardButton("◀️ Меню" if lang == 'ru' else "◀️ Меню", callback_data="back_menu"))
        
        # Отправляем баннер рефералов
        try:
            import os
            photo_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'referral.jpg')
            with open(photo_path, 'rb') as photo:
                bot.send_photo(chat_id, photo, caption=text, reply_markup=markup, parse_mode='Markdown')
        except Exception as e:
            print(f"Photo error: {e}")
            bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
    
    # Проверка и начисление бонусов
    def check_referral_rewards(user_id: int):
        """Проверить и начислить реферальные бонусы"""
        user = db.get_user(user_id)
        if not user:
            return
        
        referrals = user.get('referrals_count', 0)
        ref_stats = db.get_referral_stats(user_id)
        total_rewarded = ref_stats['total_reward_days']
        
        # Проверяем все пороги
        for threshold, reward_days in REFERRAL_REWARDS.items():
            if referrals >= threshold:
                # Проверяем, был ли уже этот бонус выдан
                # (простая логика: если общая сумма наград меньше суммы всех положенных бонусов)
                expected_total = sum([r for t, r in REFERRAL_REWARDS.items() if referrals >= t])
                
                if total_rewarded < expected_total:
                    # Начисляем недостающие дни
                    days_to_add = expected_total - total_rewarded
                    db.add_premium_days(user_id, days_to_add)
                    
                    return days_to_add
        
        return 0

# Экспортируем функции
__all__ = ['register_referral_handlers', 'show_referral']
