import asyncio
import os
import re
import shutil
import tempfile

import yt_dlp
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

TOKEN = os.environ["BOT_TOKEN"]
TIKTOK_RE = re.compile(r"https?://(?:[a-z0-9-]+\.)?tiktok\.com/\S+", re.I)
MAX_SIZE = 49 * 1024 * 1024  # ліміт Telegram для ботів ~50 МБ


def download(url: str, folder: str) -> str:
    opts = {
        "outtmpl": os.path.join(folder, "%(id)s.%(ext)s"),
        "format": "best",
        "quiet": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привіт! Надішліть посилання на TikTok-відео, і я поверну його файлом."
    )


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    match = TIKTOK_RE.search(update.message.text or "")
    if not match:
        await update.message.reply_text("Надішліть, будь ласка, посилання на TikTok.")
        return

    status = await update.message.reply_text("Завантажую...")
    tmp = tempfile.mkdtemp()
    try:
        path = await asyncio.to_thread(download, match.group(0), tmp)
        if os.path.getsize(path) > MAX_SIZE:
            await status.edit_text("Відео завелике для відправки через Telegram (понад 50 МБ).")
            return
        with open(path, "rb") as f:
            await update.message.reply_video(
                f, supports_streaming=True, read_timeout=120, write_timeout=120
            )
        await status.delete()
    except Exception:
            print(f"ERROR: {type(e).__name__}: {e}", flush=True)

    try:
        await status.edit_text(
            "Не вдалося обробити відео. Спробуйте пізніше."
        )
    except Exception as telegram_error:
        print(
            f"Telegram ERROR: {type(telegram_error).__name__}: {telegram_error}",
            flush=True,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))

    base_url = os.environ.get("RENDER_EXTERNAL_URL")
    if base_url:
        # Render: webhook, щоб безкоштовний сервіс прокидався від повідомлень
        app.run_webhook(
            listen="0.0.0.0",
            port=int(os.environ.get("PORT", 10000)),
            url_path=TOKEN,
            webhook_url=f"{base_url}/{TOKEN}",
        )
    else:
        # локальний запуск
        app.run_polling()


if __name__ == "__main__":
    main()
