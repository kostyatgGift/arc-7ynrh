from telebot.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from database import Database
from localization import get_text
from config import SEARCH_MODES
import asyncio

checker = None

def register_search_handlers(bot):
    db = Database()
    
    @bot.message_handler(func=lambda m: m.text in ["🔍 Поиск", "🔍 Пошук"])
    def search_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        if not db.can_check(message.from_user.id):
            bot.send_message(message.chat.id, get_text("limit_reached", lang))
            return
        
        show_search_modes(bot, message.chat.id, message.from_user.id, lang)
    
    def show_search_modes(bot, chat_id: int, user_id: int, lang: str):
        user = db.get_user(user_id)
        is_premium = db.is_premium(user_id)
        current_mode = user.get('search_mode', 'default')
        
        # Информация о текущем режиме
        mode_info = ""
        if current_mode == 'default':
            mode_info = get_text("mode_default", lang)
        else:
            mode_info = get_text("mode_beautiful", lang)
        
        # Статистика
        stats = db.get_search_stats(user_id)
        izoz_count = stats['found']
        limit = db.get_checks_limit(user_id)
        remaining = limit - user.get('checks_today', 0) if limit < 999999 else "♾"
        
        # Кнопки режимов
        markup = InlineKeyboardMarkup(row_width=2)
        
        default_text = "✅ 🐇 Дефолт" if current_mode == 'default' else "🐇 Дефолт"
        beautiful_text = "✅ 🦋 Красивые" if current_mode == 'beautiful' else "🦋 Красивые"
        
        if lang == 'uk':
            default_text = default_text.replace("Дефолт", "Дефолт")
            beautiful_text = beautiful_text.replace("Красивые", "Красиві")
        
        markup.add(
            InlineKeyboardButton(default_text, callback_data="mode_default"),
            InlineKeyboardButton(beautiful_text if is_premium else "🔒 Красивые", callback_data="mode_beautiful")
        )
        markup.add(InlineKeyboardButton("◀️ Меню" if lang == 'ru' else "◀️ Меню", callback_data="back_menu"))
        
        text = get_text("search_mode", lang, 
                       mode_info=mode_info, 
                       izoz_count=izoz_count, 
                       remaining=remaining)
        
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data.startswith('mode_'))
    def select_mode(call: CallbackQuery):
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        is_premium = db.is_premium(call.from_user.id)
        
        mode = call.data.replace('mode_', '')
        
        # Проверка на premium для режима beautiful
        if mode == 'beautiful' and not is_premium:
            bot.answer_callback_query(call.id, get_text("mode_need_premium", lang), show_alert=True)
            return
        
        # Сохраняем режим
        db.update_user(call.from_user.id, search_mode=mode)
        
        # Обновляем экран
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        
        # Запускаем поиск
        start_search(bot, call.message.chat.id, call.from_user.id, mode, lang)
    
    def start_search(bot, chat_id: int, user_id: int, mode: str, lang: str):
        """Запуск поиска юзернеймов"""
        
        # Проверка лимита
        if not db.can_check(user_id):
            bot.send_message(chat_id, get_text("limit_reached", lang))
            return
        
        # Используем чек
        db.use_check(user_id)
        
        # Прогресс бар
        progress_bar = "▓▓▓▓▓▓▓▓▓▓"
        mode_name = "💎 Premium" if mode == "beautiful" else "⚡ Стандарт"
        status_msg = bot.send_message(
            chat_id,
            get_text("searching", lang, mode_name=mode_name, progress_bar=progress_bar, found=0, checked=0, results="Поиск..."),
            parse_mode='Markdown'
        )
        
        # Запускаем асинхронный поиск
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            results = loop.run_until_complete(checker.search_available(mode=mode, count=1))
            
            if results and len(results) > 0:
                # Найден юзернейм
                found = results[0]
                username = found['username']
                checked = found.get('checked', 1)
                
                # Сохраняем в историю
                db.add_search_history(user_id, username, mode, True)
                
                result_text = get_text("search_result_free", lang, username=username)
                
                final_text = get_text("searching", lang, 
                                    mode_name=mode_name,
                                    progress_bar=progress_bar, 
                                    found=1, 
                                    checked=checked, 
                                    results=result_text)
                
                bot.edit_message_text(final_text, chat_id, status_msg.message_id, parse_mode='Markdown')
                
                # Кнопка повторить
                markup = InlineKeyboardMarkup()
                markup.add(InlineKeyboardButton("🔄 Повторить" if lang == 'ru' else "🔄 Повторити", callback_data=f"mode_{mode}"))
                markup.add(InlineKeyboardButton("◀️ Меню" if lang == 'ru' else "◀️ Меню", callback_data="back_menu"))
                
                bot.send_message(chat_id, get_text("search_complete", lang), reply_markup=markup)
            else:
                # Ничего не найдено
                db.add_search_history(user_id, "", mode, False)
                
                result_text = get_text("search_result_taken", lang)
                final_text = get_text("searching", lang, 
                                    mode_name=mode_name,
                                    progress_bar=progress_bar, 
                                    found=0, 
                                    checked=30, 
                                    results=result_text)
                
                bot.edit_message_text(final_text, chat_id, status_msg.message_id, parse_mode='Markdown')
                
                # Кнопка повторить
                markup = InlineKeyboardMarkup()
                markup.add(InlineKeyboardButton("🔄 Попробовать ещё" if lang == 'ru' else "🔄 Спробувати ще", callback_data=f"mode_{mode}"))
                markup.add(InlineKeyboardButton("◀️ Меню" if lang == 'ru' else "◀️ Меню", callback_data="back_menu"))
                bot.send_message(chat_id, "Попробуй ещё раз!" if lang == 'ru' else "Спробуй ще раз!", reply_markup=markup)
        
        except Exception as e:
            bot.edit_message_text(get_text("error", lang), chat_id, status_msg.message_id)
            print(f"Search error: {e}")
        
        finally:
            loop.close()
    
    @bot.callback_query_handler(func=lambda c: c.data == 'back_menu')
    def back_menu(call: CallbackQuery):
        from handlers.start import show_main_menu
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_main_menu(bot, call.message.chat.id, call.from_user.id, lang)
