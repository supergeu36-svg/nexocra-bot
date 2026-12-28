
import os
import re
import sqlite3
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN")
DB = "users.db"

conn = sqlite3.connect(DB, check_same_thread=False)
conn.execute("""
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY
)
""")
conn.commit()


def extract_users(text):
    return list(dict.fromkeys(
        u.lower() for u in re.findall(
            r'(?<!\w)@[A-Za-z0-9_]{5,32}', text
        )
    ))


def add_users(users):
    conn.executemany(
        "INSERT OR IGNORE INTO users VALUES (?)",
        [(u,) for u in users]
    )
    conn.commit()


def get_users():
    return {
        row[0] for row in conn.execute(
            "SELECT username FROM users"
        ).fetchall()
    }


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["mode"] = None

    keyboard = [
        ["📥 Запомнить выбор"],
        ["🧹 Сделать мне список"],
        ["📊 Моя база"]
    ]

    await update.message.reply_text(
        "Привет! Выбери режим работы 👇",
        reply_markup=ReplyKeyboardMarkup(
            keyboard, resize_keyboard=True
        )
    )


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    mode = context.user_data.get("mode")

    if text == "📥 Запомнить выбор":
        context.user_data["mode"] = "remember"
        await update.message.reply_text(
            "Отправляй списки юзеров. Напиши СТОП, когда закончишь."
        )
        return

    if text == "🧹 Сделать мне список":
        context.user_data["mode"] = "filter"
        await update.message.reply_text(
            "Отправь список. Я уберу уже сохранённые юзы."
        )
        return

    if text == "📊 Моя база":
        await update.message.reply_text(
            f"В базе сохранено: {len(get_users())} юзернеймов."
        )
        return

    if mode == "remember":
        if text.upper() == "СТОП":
            context.user_data["mode"] = None
            await update.message.reply_text(
                f"✅ Запоминание завершено. В базе: {len(get_users())} юзов."
            )
            return

        users = extract_users(text)

        if users:
            before = len(get_users())
            add_users(users)
            added = len(get_users()) - before

            await update.message.reply_text(
                f"✅ Получено: {len(users)}\n"
                f"Новых сохранено: {added}"
            )
        else:
            await update.message.reply_text("Юзернеймы не найдены.")

        return

    if mode == "filter":
        users = extract_users(text)
        saved = get_users()
        new_users = [u for u in users if u not in saved]

        context.user_data["mode"] = None

        if new_users:
            lines = []

            for i in range(0, len(new_users), 2):
                first = new_users[i]
                second = (
                    new_users[i + 1]
                    if i + 1 < len(new_users)
                    else ""
                )

                number = i // 2 + 1

                if second:
                    lines.append(
                        f"{number}. {first} — {second}"
                    )
                else:
                    lines.append(
                        f"{number}. {first}"
                    )

            await update.message.reply_text(
                "🆕 Новые юзернеймы:\n\n" + "\n".join(lines)
            )
        else:
            await update.message.reply_text(
                "Все юзернеймы уже есть в базе."
            )

        return

    await update.message.reply_text(
        "Выбери режим в меню командой /start."
    )


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["mode"] = None
    await update.message.reply_text("Режим остановлен.")


def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle)
    )

    app.run_polling()


if __name__ == "__main__":
    main()
