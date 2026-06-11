from telebot.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from database import Database
from localization import get_text
from config import ADMIN_IDS, TARIFFS

def register_admin_handlers(bot):
    db = Database()
    
    def is_admin(user_id: int) -> bool:
        return user_id in ADMIN_IDS
    
    @bot.message_handler(commands=['admin'])
    def admin_panel(message: Message):
        if not is_admin(message.from_user.id):
            bot.send_message(message.chat.id, "❌ Доступ запрещён")
            return
        
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        show_admin_panel(bot, message.chat.id, lang)
    
    def show_admin_panel(bot, chat_id: int, lang: str):
        markup = InlineKeyboardMarkup(row_width=2)
        markup.add(
            InlineKeyboardButton("📊 Статистика", callback_data="admin_stats"),
            InlineKeyboardButton("👥 Пользователи", callback_data="admin_users")
        )
        markup.add(
            InlineKeyboardButton("💎 Выдать Premium", callback_data="admin_grant"),
            InlineKeyboardButton("📢 Рассылка", callback_data="admin_broadcast")
        )
        markup.add(
            InlineKeyboardButton("⚙️ Настройки", callback_data="admin_settings"),
            InlineKeyboardButton("🔄 Обновить", callback_data="admin_refresh")
        )
        markup.add(
            InlineKeyboardButton("❌ Закрыть", callback_data="admin_close")
        )
        
        text = get_text("admin_panel", lang)
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_stats')
    def show_stats(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        stats = db.get_stats()
        
        text = get_text("admin_stats", lang,
                       total=stats['total'],
                       today_new=stats['today_new'],
                       premium=stats['premium_count'],
                       income=stats['total_income'])
        
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("◀️ Назад", callback_data="admin_back"))
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_users')
    def show_users(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        users = db.get_all_users()
        
        text = f"👥 **Пользователи** (всего: {len(users)})\n\n"
        
        for u in users[:30]:
            name = u.get('first_name', 'Без имени')[:15]
            user_id = u['user_id']
            tariff = u.get('tariff', 'free')
            premium = "💎" if db.is_premium(user_id) else "🆓"
            
            text += f"{premium} `{user_id}` - {name} ({tariff})\n"
        
        if len(users) > 30:
            text += f"\n... и ещё {len(users) - 30}"
        
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("◀️ Назад", callback_data="admin_back"))
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_grant')
    def grant_premium_start(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        bot.edit_message_text(
            "💎 **Выдача Premium**\n\nОтправь ID пользователя:",
            call.message.chat.id,
            call.message.message_id,
            parse_mode='Markdown'
        )
        
        bot.register_next_step_handler(call.message, process_grant_user_id, bot, call.message.chat.id)
    
    def process_grant_user_id(message: Message, bot, admin_chat_id: int):
        try:
            target_user_id = int(message.text.strip())
            user = db.get_user(target_user_id)
            
            if not user:
                bot.send_message(admin_chat_id, "❌ Пользователь не найден")
                return
            
            # Показываем тарифы
            markup = InlineKeyboardMarkup(row_width=1)
            
            for key, tariff in TARIFFS.items():
                markup.add(InlineKeyboardButton(
                    f"{tariff['name']} ({tariff['duration_days']} дней)",
                    callback_data=f"grant_{target_user_id}_{key}"
                ))
            
            markup.add(InlineKeyboardButton("❌ Отмена", callback_data="admin_back"))
            
            bot.send_message(
                admin_chat_id,
                f"👤 Пользователь: `{target_user_id}` ({user.get('first_name', 'Без имени')})\n\nВыбери тариф:",
                reply_markup=markup,
                parse_mode='Markdown'
            )
        except:
            bot.send_message(admin_chat_id, "❌ Неверный ID")
    
    @bot.callback_query_handler(func=lambda c: c.data.startswith('grant_'))
    def grant_premium_execute(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        parts = call.data.split('_')
        if len(parts) < 3:
            return
        
        target_user_id = int(parts[1])
        tariff_key = parts[2]
        
        if tariff_key not in TARIFFS:
            bot.answer_callback_query(call.id, "❌ Неверный тариф")
            return
        
        tariff = TARIFFS[tariff_key]
        
        # Активируем Premium
        db.activate_premium(target_user_id, tariff_key, tariff['duration_days'])
        
        # Сохраняем платёж
        db.add_payment(
            target_user_id,
            0,  # бесплатно от админа
            tariff_key,
            'admin',
            'completed'
        )
        
        bot.answer_callback_query(call.id, f"✅ Premium выдан пользователю {target_user_id}")
        
        # Уведомляем пользователя
        user = db.get_user(target_user_id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        try:
            bot.send_message(
                target_user_id,
                f"✅ Администратор активировал для тебя Premium на {tariff['duration_days']} дней!" if lang == 'ru' else f"✅ Адміністратор активував для тебе Premium на {tariff['duration_days']} днів!"
            )
        except:
            pass
        
        bot.edit_message_text(
            f"✅ Premium ({tariff['name']}) выдан пользователю `{target_user_id}`",
            call.message.chat.id,
            call.message.message_id,
            parse_mode='Markdown'
        )
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_broadcast')
    def broadcast_start(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        bot.edit_message_text(
            "📢 **Рассылка**\n\nОтправь текст сообщения для рассылки всем пользователям:",
            call.message.chat.id,
            call.message.message_id,
            parse_mode='Markdown'
        )
        
        bot.register_next_step_handler(call.message, process_broadcast, bot, call.message.chat.id)
    
    def process_broadcast(message: Message, bot, admin_chat_id: int):
        text = message.text
        users = db.get_all_users()
        
        status_msg = bot.send_message(admin_chat_id, "📢 Начинаю рассылку...")
        
        sent = 0
        errors = 0
        
        for user in users:
            try:
                bot.send_message(user['user_id'], text, parse_mode='Markdown')
                sent += 1
            except:
                errors += 1
        
        bot.edit_message_text(
            f"✅ Рассылка завершена!\n\n✅ Отправлено: {sent}\n❌ Ошибок: {errors}",
            admin_chat_id,
            status_msg.message_id
        )
    
    @bot.callback_query_handler(func=lambda c: c.data in ['admin_back', 'admin_refresh'])
    def admin_back(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_admin_panel(bot, call.message.chat.id, lang)
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_settings')
    def admin_settings(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        markup = InlineKeyboardMarkup(row_width=1)
        markup.add(
            InlineKeyboardButton("💬 Изменить поддержку", callback_data="admin_set_support"),
            InlineKeyboardButton("📢 Изменить каналы", callback_data="admin_set_channels"),
            InlineKeyboardButton("◀️ Назад", callback_data="admin_back")
        )
        
        support = db.get_setting('support_username')
        text = f"⚙️ **Настройки бота**\n\n💬 Текущая поддержка: @{support}\n\nВыбери что изменить:"
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_set_support')
    def set_support_start(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        bot.edit_message_text(
            "💬 **Изменение поддержки**\n\nОтправь новый username поддержки (без @):",
            call.message.chat.id,
            call.message.message_id,
            parse_mode='Markdown'
        )
        
        bot.register_next_step_handler(call.message, process_set_support, bot, call.message.chat.id)
    
    def process_set_support(message: Message, bot, admin_chat_id: int):
        new_support = message.text.strip().replace('@', '')
        db.set_setting('support_username', new_support)
        
        bot.send_message(admin_chat_id, f"✅ Поддержка изменена на @{new_support}")
    
    @bot.callback_query_handler(func=lambda c: c.data == 'admin_close')
    def admin_close(call: CallbackQuery):
        if not is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "❌ Доступ запрещён")
            return
        
        bot.delete_message(call.message.chat.id, call.message.message_id)
