#!/usr/bin/python

import sys
sys.dont_write_bytecode = True
import os

import time
import logging
import telebot
from telebot.types import ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from telebot.util import antiflood

from config import (
    API_TOKEN,
    CHANNEL_CID,
    SUPPORT_LINK,
    DEFAULT_LANG,
    SPAM_LIMIT_SECONDS,
    POINTS_PER_DOLLAR,
    HISTORY_LIMIT,
    LOG_FILE,
    GIFT_CARDS,
)
from texts import text
from DDL import setup_database
from DML import add_log, seed_giftcards, update_user_login, record_purchase, record_redeem
from DQL import get_user_points, get_card_id, get_user_history

os.makedirs('logs',exist_ok=True)

logging.basicConfig(
    filename=os.path.join('logs','filmate.log'),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    encoding="utf-8",
)

bot = telebot.TeleBot(API_TOKEN, num_threads=10)

user_steps = dict()
last_message_times = dict()
active_inline_msg = dict()
hideboard = ReplyKeyboardRemove()


def get_user_lang(cid):
    return DEFAULT_LANG


def listener(messages):
    for m in messages:
        if m.content_type == 'text':
            log_text = f'{m.chat.first_name} [{m.chat.id}]: {m.text}'
            print(log_text)
            logging.info(log_text)


bot.set_update_listener(listener)


def send_message(*args, **kwargs):
    try:
        return antiflood(bot.send_message, *args, **kwargs)
    except telebot.apihelper.ApiTelegramException:
        print('bot was blocked by the user')
    except Exception as e:
        logging.error('send_message error', exc_info=True)
        print(repr(e))


def is_spam(cid):
    now = time.time()
    last_time = last_message_times.get(cid, 0)
    if now - last_time < SPAM_LIMIT_SECONDS:
        return True
    last_message_times[cid] = now
    return False


def clear_previous_inline(cid):
    if cid in active_inline_msg:
        try:
            bot.edit_message_reply_markup(cid, active_inline_msg[cid], reply_markup=None)
        except Exception:
            pass
        active_inline_msg.pop(cid, None)


def get_main_keyboard(lang):
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(text[lang]['btn_buy'], text[lang]['btn_redeem'])
    keyboard.add(text[lang]['btn_points'], text[lang]['btn_history'])
    keyboard.add(text[lang]['btn_support'])
    return keyboard


def get_cards_keyboard(lang):
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=3)
    keyboard.add(*GIFT_CARDS.keys())
    keyboard.add(text[lang]['btn_back'])
    return keyboard


def gen_confirm_markup(action, card_type, price, points, lang):
    markup = InlineKeyboardMarkup()
    if action == 'REDEEM':
        label = text[lang]['inline_redeem'].format(card_type=card_type, points=points)
        markup.add(InlineKeyboardButton(label, callback_data=f'REDEEM|{card_type}'))
    else:
        label = text[lang]['inline_buy'].format(card_type=card_type, price=price)
        markup.add(InlineKeyboardButton(label, callback_data=f'BUY|{card_type}'))
    return markup


@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    call_id = call.id
    cid = call.message.chat.id
    mid = call.message.message_id
    data = call.data
    lang = get_user_lang(cid)

    print(f'call id: {call_id}, cid: {cid}, mid: {mid}, data: {data}')
    logging.info(f'Callback from {cid}: {data}')

    if is_spam(cid):
        bot.answer_callback_query(call_id, text[lang]['spam_alert'], show_alert=True)
        return

    if '|' in data:
        action, card_type = data.split('|', 1)
        if card_type not in GIFT_CARDS:
            bot.answer_callback_query(call_id, text[lang]['unknown_button'])
            return

        price = GIFT_CARDS[card_type]
        points = price * POINTS_PER_DOLLAR
        first_name = call.message.chat.first_name or 'User'

        update_user_login(cid, first_name)
        card_id = get_card_id(card_type)

        if action == 'REDEEM':
            user_points = get_user_points(cid)
            if user_points < points:
                msg_text = text[lang]['redeem_not_enough'].format(
                    card_type=card_type,
                    points=points,
                    user_points=user_points,
                )
                add_log(cid, "REDEEM_FAILED", f"Not enough points for {card_type}")
            else:
                new_points = record_redeem(cid, card_id, points)
                msg_text = text[lang]['redeem_success'].format(
                    card_type=card_type,
                    card_id=card_id,
                    cid=cid,
                    points=points,
                    new_points=new_points,
                    support_link=SUPPORT_LINK,
                )
                add_log(cid, "REDEEM_SUCCESS", f"Redeemed {card_type} using {points} points")
        else:
            total_points = record_purchase(cid, card_id, price, points)
            msg_text = text[lang]['buy_success'].format(
                card_type=card_type,
                price=price,
                points=points,
                card_id=card_id,
                cid=cid,
                total_points=total_points,
                support_link=SUPPORT_LINK,
            )
            add_log(cid, "BUY_SUCCESS", f"Bought {card_type} for ${price}")

        user_steps.pop(cid, None)
        active_inline_msg.pop(cid, None)

        bot.answer_callback_query(call_id, text[lang]['callback_success'])
        bot.edit_message_text(msg_text, cid, mid, reply_markup=None)

        if CHANNEL_CID:
            try:
                channel_msg = text[lang]['channel_transaction'].format(
                    cid=cid,
                    first_name=first_name,
                    text=msg_text,
                )
                send_message(CHANNEL_CID, channel_msg)
            except Exception:
                pass
    else:
        bot.answer_callback_query(call_id, text[lang]['unknown_button'])
        bot.edit_message_reply_markup(cid, mid, reply_markup=None)


@bot.message_handler(commands=['start'])
def send_welcome(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        send_message(cid, text[lang]['spam_wait'])
        return

    clear_previous_inline(cid)
    first_name = message.chat.first_name or 'User'
    update_user_login(cid, first_name)

    msg_text = text[lang]['welcome'].format(
        first_name=first_name,
        points_per_dollar=POINTS_PER_DOLLAR,
    )
    send_message(cid, msg_text, reply_markup=get_main_keyboard(lang))


@bot.message_handler(commands=['help'])
def help_command(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        return

    clear_previous_inline(cid)
    msg_text = text[lang]['help_menu'].format(history_limit=HISTORY_LIMIT)
    send_message(cid, msg_text, reply_markup=get_main_keyboard(lang))


@bot.message_handler(commands=['buy'])
@bot.message_handler(func=lambda message: message.text == text[get_user_lang(message.chat.id)]['btn_buy'])
def button_buy_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        send_message(cid, text[lang]['spam_short'])
        return

    clear_previous_inline(cid)
    user_steps[cid] = 'BUY'
    send_message(cid, text[lang]['buy_prompt'], reply_markup=get_cards_keyboard(lang))


@bot.message_handler(commands=['redeem'])
@bot.message_handler(func=lambda message: message.text == text[get_user_lang(message.chat.id)]['btn_redeem'])
def button_redeem_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        send_message(cid, text[lang]['spam_short'])
        return

    clear_previous_inline(cid)
    user_steps[cid] = 'REDEEM'
    points = get_user_points(cid)
    msg_text = text[lang]['redeem_prompt'].format(
        points=points,
        points_per_dollar=POINTS_PER_DOLLAR,
        sample_points=10 * POINTS_PER_DOLLAR,
    )
    send_message(cid, msg_text, reply_markup=get_cards_keyboard(lang))


@bot.message_handler(commands=['points'])
@bot.message_handler(func=lambda message: message.text == text[get_user_lang(message.chat.id)]['btn_points'])
def button_points_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        return

    clear_previous_inline(cid)
    points = get_user_points(cid)
    msg_text = text[lang]['points_info'].format(
        first_name=message.chat.first_name or 'User',
        points=points,
    )
    send_message(cid, msg_text, reply_markup=get_main_keyboard(lang))


@bot.message_handler(commands=['history'])
@bot.message_handler(func=lambda message: message.text == text[get_user_lang(message.chat.id)]['btn_history'])
def button_history_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        return

    clear_previous_inline(cid)
    rows = get_user_history(cid)

    if not rows:
        send_message(cid, text[lang]['history_empty'], reply_markup=get_main_keyboard(lang))
        return

    msg_text = text[lang]['history_header'].format(history_limit=HISTORY_LIMIT)
    for card_type, amount, pts, created_at in rows:
        msg_text += text[lang]['history_row'].format(
            card_type=card_type,
            amount=amount,
            pts=pts,
            created_at=created_at,
        )
    send_message(cid, msg_text, reply_markup=get_main_keyboard(lang))


@bot.message_handler(commands=['support'])
@bot.message_handler(func=lambda message: message.text == text[get_user_lang(message.chat.id)]['btn_support'])
def button_support_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        return

    clear_previous_inline(cid)
    user_steps[cid] = 'SUPPORT'
    msg_text = text[lang]['support_info'].format(
        points_per_dollar=POINTS_PER_DOLLAR,
        support_link=SUPPORT_LINK,
    )
    send_message(cid, msg_text, reply_markup=get_main_keyboard(lang))


@bot.message_handler(commands=['cancel'])
@bot.message_handler(func=lambda message: message.text == text[get_user_lang(message.chat.id)]['btn_back'])
def button_back_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        return

    clear_previous_inline(cid)
    user_steps.pop(cid, None)
    send_message(cid, text[lang]['back_to_main'], reply_markup=get_main_keyboard(lang))


@bot.message_handler(func=lambda message: message.text in GIFT_CARDS)
def card_button_handler(message):
    cid = message.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        send_message(cid, text[lang]['spam_click'])
        return

    clear_previous_inline(cid)
    card_type = message.text
    price = GIFT_CARDS[card_type]
    points = price * POINTS_PER_DOLLAR
    step = user_steps.get(cid, 'BUY')

    markup = gen_confirm_markup(step, card_type, price, points, lang)

    if step == 'REDEEM':
        user_pts = get_user_points(cid)
        prompt_text = text[lang]['card_confirm_redeem'].format(
            user_pts=user_pts,
            card_type=card_type,
            points=points,
        )
    else:
        prompt_text = text[lang]['card_confirm_buy'].format(
            card_type=card_type,
            price=price,
            points=points,
        )

    sent_msg = send_message(cid, prompt_text, reply_markup=markup)
    if sent_msg:
        active_inline_msg[cid] = sent_msg.message_id


@bot.message_handler(func=lambda message: True, content_types=['text'])
def command_default(m):
    cid = m.chat.id
    lang = get_user_lang(cid)
    if is_spam(cid):
        return

    clear_previous_inline(cid)

    if user_steps.get(cid) == 'SUPPORT':
        user_steps.pop(cid, None)
        add_log(cid, "SUPPORT_MESSAGE", m.text)
        if CHANNEL_CID:
            try:
                bot.forward_message(CHANNEL_CID, cid, m.message_id)
            except Exception:
                pass
        msg_text = text[lang]['support_sent'].format(support_link=SUPPORT_LINK)
        send_message(cid, msg_text, reply_markup=get_main_keyboard(lang))
        return

    msg_text = text[lang]['unknown_message'].format(msg=m.text)
    send_message(cid, msg_text, reply_to_message_id=m.message_id)


def main():
    setup_database()
    seed_giftcards()
    logging.info("Database connected and Bot is running...")
    print("Database connected and Bot is running...")
    bot.infinity_polling(skip_pending=True)


if __name__ == "__main__":
    main()