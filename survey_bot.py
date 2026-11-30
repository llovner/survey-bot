import telebot
import os
from datetime import datetime
from dotenv import load_dotenv
from telebot import types

load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID").strip())  # твой Telegram ID (только цифры)
CHAT_ID = os.getenv("CHAT_ID")                 # ID канала для заявок (необязательно)

if not BOT_TOKEN or not ADMIN_ID:
    raise SystemExit("Заполни .env: TELEGRAM_BOT_TOKEN и ADMIN_ID")

bot = telebot.TeleBot(BOT_TOKEN)

# ---------- Вопросы ----------
QUESTIONS = [
    "1️⃣ Как вас зовут?",
    "2️⃣ Из какого вы города?",
    "3️⃣ Напишите ваш вопрос или комментарий (или «-», если без комментария):",
]

# Храним состояние: {user_id: {"chat_id": ..., "step": 0, "answers": []}}
sessions = {}


def main_menu():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("📝 Пройти опрос", callback_data="start_survey"))
    return kb


# ---------- Обычные команды ----------

@bot.message_handler(commands=["start"])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! 👋 Я бот-опросник.\n\n"
        "Отвечу на 3 коротких вопроса — и ваши ответы придут организатору.",
        reply_markup=main_menu(),
    )


@bot.message_handler(commands=["help"])
def help_cmd(message):
    bot.send_message(
        message.chat.id,
        "🤖 Что я умею:\n\n"
        "• Кнопка «Пройти опрос» — 3 вопроса\n"
        "• /cancel — прервать опрос в любой момент",
        reply_markup=main_menu(),
    )


@bot.message_handler(commands=["cancel"])
def cancel(message):
    if message.from_user.id in sessions:
        del sessions[message.from_user.id]
        bot.send_message(message.chat.id, "Опрос прерван. Начать заново — /start 🙂")
    else:
        bot.send_message(message.chat.id, "Активный опрос не найден. Начать: /start")


@bot.message_handler(commands=["myid"])
def send_my_id(message):
    bot.reply_to(message, f"Твой ID: {message.from_user.id}\nADMIN_ID в .env: {ADMIN_ID}")


@bot.message_handler(commands=["test"])
def test_send(message):
    try:
        bot.send_message(ADMIN_ID, "✅ Тест: бот может писать админу!")
        bot.reply_to(message, "Тест отправлен админу. Проверь личку!")
    except Exception as e:
        print(f"ОШИБКА ОТПРАВКИ АДМИНУ: {e}")
        bot.reply_to(message, f"Не получилось: {e}")


# ---------- Кнопка «Пройти опрос» ----------

@bot.callback_query_handler(func=lambda call: call.data == "start_survey")
def begin_survey(call):
    user_id = call.from_user.id
    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass  # запрос мог устареть — это нормально, не роняем бота
    sessions[user_id] = {"chat_id": call.message.chat.id, "step": 0, "answers": []}
    bot.send_message(call.message.chat.id, QUESTIONS[0])


# ---------- Ответы на вопросы ----------

@bot.message_handler(func=lambda message: True)
def handle_answer(message):
    user_id = message.from_user.id
    if user_id not in sessions:
        bot.reply_to(message, "Чтобы начать опрос, нажми кнопку или /start", reply_markup=main_menu())
        return

    session = sessions[user_id]
    session["answers"].append(message.text)
    session["step"] += 1

    if session["step"] < len(QUESTIONS):
        bot.send_message(message.chat.id, QUESTIONS[session["step"]])
        return

    # Опрос завершён — формируем сводку со временем
    summary = (
        "📋 Новый ответ из опроса\n"
        f"🗓 Время: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
        f"Имя: {session['answers'][0]}\n"
        f"Город: {session['answers'][1]}\n"
        f"Комментарий: {session['answers'][2]}\n"
        f"Telegram: @{message.from_user.username or 'нет username'}"
    )

    # Куда слать: в канал (если указан) и админу
    targets = []
    if CHAT_ID:
        targets.append(int(CHAT_ID))
    targets.append(ADMIN_ID)

    for target in targets:
        try:
            bot.send_message(target, summary)
            print(f"Сводка отправлена в {target}")
        except Exception as e:
            print(f"ОШИБКА отправки в {target}: {e}")

    del sessions[user_id]
    bot.send_message(
        message.chat.id,
        "Спасибо! ✅ Ваши ответы отправлены.\n"
        "С вами свяжутся, если потребуется.",
        reply_markup=main_menu(),
    )


@bot.message_handler(commands=["stats"])
def stats(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "Эта команда только для администратора 🙂")
        return
    bot.reply_to(
        message,
        f"Прошли опрос: {len(sessions)} человек(а) прямо сейчас в процессе.\n"
        "Полные ответы приходят мне в личку после завершения.",
    )


if __name__ == "__main__":
    print(f"Бот-опросник запущен! ADMIN_ID: {ADMIN_ID}, канал: {CHAT_ID or 'не указан'}")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)
        except Exception as e:
            print(f"Ошибка соединения: {e}. Перезапуск через 15 секунд...")
            import time
            time.sleep(15)
