from telebot.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery
from database import Database
from localization import get_text
from config import TARIFFS

def register_premium_handlers(bot):
    db = Database()
    
    @bot.message_handler(func=lambda m: m.text in ["💎 Магазин", "💎 Магазин"])
    def shop_menu(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        show_shop(bot, message.chat.id, message.from_user.id, lang)
    
    def show_shop(bot, chat_id: int, user_id: int, lang: str):
        """Показать магазин с тарифами"""
        
        # Формируем список тарифов для текста
        tariff_list = ""
        for key, tariff in TARIFFS.items():
            name = tariff['name']
            price_stars = tariff['price_stars']
            price_rub = tariff['price_rub']
            
            if lang == 'ru':
                tariff_list += f"• {name} - {price_stars}⭐ / {price_rub}₽\n"
            else:
                tariff_list += f"• {name} - {price_stars}⭐ / {price_rub}₴\n"
        
        support = db.get_setting('support_username') or 'support'
        text = get_text("shop", lang, support=support, user_id=user_id)
        
        # Кнопки тарифов
        markup = InlineKeyboardMarkup(row_width=1)
        
        for key, tariff in TARIFFS.items():
            name = tariff['name']
            price_stars = tariff['price_stars']
            price_rub = tariff['price_rub']
            
            button_text = f"{name} - {price_stars}⭐ / {price_rub}₽" if lang == 'ru' else f"{name} - {price_stars}⭐ / {price_rub}₴"
            markup.add(InlineKeyboardButton(button_text, callback_data=f"buy_{key}"))
        
        markup.add(InlineKeyboardButton("◀️ Меню" if lang == 'ru' else "◀️ Меню", callback_data="back_menu"))
        
        # Отправляем баннер магазина
        try:
            import os
            photo_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'shop.jpg')
            with open(photo_path, 'rb') as photo:
                bot.send_photo(chat_id, photo, caption=text, reply_markup=markup, parse_mode='Markdown')
        except Exception as e:
            print(f"Photo error: {e}")
            bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data.startswith('buy_'))
    def select_tariff(call: CallbackQuery):
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        tariff_key = call.data.replace('buy_', '')
        
        if tariff_key not in TARIFFS:
            bot.answer_callback_query(call.id, "Ошибка: неверный тариф")
            return
        
        tariff = TARIFFS[tariff_key]
        
        # Показываем способы оплаты
        markup = InlineKeyboardMarkup(row_width=1)
        markup.add(
            InlineKeyboardButton(f"⭐ Оплата Stars ({tariff['price_stars']}⭐)", callback_data=f"pay_stars_{tariff_key}"),
            InlineKeyboardButton(f"💳 Оплата рублями ({tariff['price_rub']}₽)" if lang == 'ru' else f"💳 Оплата гривнями ({tariff['price_rub']}₴)", callback_data=f"pay_manual_{tariff_key}"),
            InlineKeyboardButton("◀️ Назад" if lang == 'ru' else "◀️ Назад", callback_data="back_shop")
        )
        
        text = get_text("payment_method", lang, 
                       tariff=tariff['name'], 
                       price_stars=tariff['price_stars'], 
                       price_rub=tariff['price_rub'])
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data.startswith('pay_stars_'))
    def pay_with_stars(call: CallbackQuery):
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        tariff_key = call.data.replace('pay_stars_', '')
        
        if tariff_key not in TARIFFS:
            bot.answer_callback_query(call.id, "Ошибка: неверный тариф")
            return
        
        tariff = TARIFFS[tariff_key]
        
        try:
            # Создаём инвойс для Telegram Stars
            bot.send_invoice(
                call.message.chat.id,
                title=f"Premium {tariff['name']}",
                description=f"Активация Premium на {tariff['duration_days']} дней",
                invoice_payload=f"{tariff_key}_{call.from_user.id}",
                provider_token="",
                currency="XTR",
                prices=[LabeledPrice(label=f"Premium {tariff['name']}", amount=tariff['price_stars'])],
                start_parameter="premium"
            )
            
            bot.answer_callback_query(call.id, "✅ Инвойс создан")
        except Exception as e:
            # Если Stars недоступны, предлагаем оплату через админа
            bot.answer_callback_query(call.id, "⚠️ Оплата Stars временно недоступна", show_alert=True)
            
            support = db.get_setting('support_username') or 'support'
            text = get_text("payment_manual", lang,
                           tariff=tariff['name'],
                           price=tariff['price_rub'],
                           support=support,
                           user_id=call.from_user.id)
            
            bot.send_message(call.message.chat.id, text, parse_mode='Markdown')
    
    @bot.callback_query_handler(func=lambda c: c.data.startswith('pay_manual_'))
    def pay_manual(call: CallbackQuery):
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        tariff_key = call.data.replace('pay_manual_', '')
        
        if tariff_key not in TARIFFS:
            bot.answer_callback_query(call.id, "Ошибка: неверный тариф")
            return
        
        tariff = TARIFFS[tariff_key]
        
        support = db.get_setting('support_username') or 'support'
        text = get_text("payment_manual", lang,
                       tariff=tariff['name'],
                       price=tariff['price_rub'],
                       support=support,
                       user_id=call.from_user.id)
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode='Markdown')
    
    @bot.pre_checkout_query_handler(func=lambda q: True)
    def handle_pre_checkout(pre_checkout: PreCheckoutQuery):
        bot.answer_pre_checkout_query(pre_checkout.id, ok=True)
    
    @bot.message_handler(content_types=['successful_payment'])
    def handle_successful_payment(message: Message):
        user = db.get_user(message.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        payload = message.successful_payment.invoice_payload
        parts = payload.split('_')
        tariff_key = parts[0]
        
        if tariff_key in TARIFFS:
            tariff = TARIFFS[tariff_key]
            
            # Активируем Premium
            db.activate_premium(message.from_user.id, tariff_key, tariff['duration_days'])
            
            # Сохраняем платёж
            db.add_payment(
                message.from_user.id,
                tariff['price_rub'],
                tariff_key,
                'stars',
                'completed'
            )
            
            text = get_text("payment_stars", lang, days=tariff['duration_days'])
            bot.send_message(message.chat.id, text)
    
    @bot.callback_query_handler(func=lambda c: c.data == 'back_shop')
    def back_shop(call: CallbackQuery):
        user = db.get_user(call.from_user.id)
        lang = user.get('language', 'ru') if user else 'ru'
        
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_shop(bot, call.message.chat.id, call.from_user.id, lang)
