import os
import datetime
import logging
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from google import genai
from google.genai.errors import ClientError
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# Initialize Gemini Client
gemini_client = genai.Client()

# Dummy HTTP server to satisfy Render health check requirements
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

    def log_message(self, format, *args):
        return  # Silence HTTP logs

def run_health_check_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

def fetch_gemini_quote() -> str:
    """Calls Gemini API to generate an inspirational quote in English and Burmese."""
    prompt = (
        "Give me one inspirational quote with the author's name. "
        "Provide it in both English and Burmese.\n\n"
        "Format the output strictly as:\n"
        "🌟 **Quote of the Day** 🌟\n\n"
        "🇬🇧 **English:**\n"
        "[English quote here] — [Author]\n\n"
        "🇲🇲 **မြန်မာ:**\n"
        "[Burmese translation here] — [Author in Burmese]"
    )
    
    try:
        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text
    except Exception as e:
        logging.error(f"Gemini API Error: {e}")
        return (
            "🌟 **Quote of the Day** 🌟\n\n"
            "🇬🇧 **English:**\nIn the middle of every difficulty lies opportunity. — Albert Einstein\n\n"
            "🇲🇲 **မြန်မာ:**\nခက်ခဲမှုတိုင်း၏ အလယ်ဗဟိုတွင် အခွင့်အလမ်းရှိသည်။ — အဲလ်ဘတ် အိုင်းစတိုင်း"
        )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Subscribes the user to daily quotes."""
    chat_id = update.effective_chat.id
    job_name = f"daily_quote_{chat_id}"
    
    current_jobs = context.job_queue.get_jobs_by_name(job_name)
    for job in current_jobs:
        job.schedule_removal()

    # Schedule daily delivery at 08:00 AM UTC
    target_time = datetime.time(hour=8, minute=0, second=0)
    context.job_queue.run_daily(
        send_daily_quote,
        time=target_time,
        chat_id=chat_id,
        name=job_name
    )

    welcome_text = (
        "👋 **Welcome!**\n\n"
        "You are now subscribed to **Daily AI Quotes** powered by Gemini!\n"
        "You will receive a new quote in English & Burmese every day at 08:00 AM.\n\n"
        "Commands:\n"
        "/quote - Get a new Gemini quote right now\n"
        "/stop - Stop daily quotes"
    )
    await update.message.reply_text(welcome_text, parse_mode="Markdown")

async def send_daily_quote(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Callback triggered by JobQueue daily."""
    job = context.job
    formatted_message = fetch_gemini_quote()
    await context.bot.send_message(
        chat_id=job.chat_id, 
        text=formatted_message, 
        parse_mode="Markdown"
    )

async def manual_quote(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends an instant Gemini quote upon user request."""
    await update.message.reply_chat_action("typing")
    formatted_message = fetch_gemini_quote()
    await update.message.reply_text(formatted_message, parse_mode="Markdown")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Unsubscribes the user."""
    chat_id = update.effective_chat.id
    job_name = f"daily_quote_{chat_id}"
    current_jobs = context.job_queue.get_jobs_by_name(job_name)
    
    if current_jobs:
        for job in current_jobs:
            job.schedule_removal()
        await update.message.reply_text("❌ Unsubscribed from daily quotes.")
    else:
        await update.message.reply_text("You don't have an active subscription.")

def main():
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not bot_token:
        raise ValueError("Please set the TELEGRAM_BOT_TOKEN environment variable.")

    # Start health check server in background
    threading.Thread(target=run_health_check_server, daemon=True).start()

    app = Application.builder().token(bot_token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("quote", manual_quote))
    app.add_handler(CommandHandler("stop", stop))

    print("Bot with Gemini integration is running on Render...")
    app.run_polling()

if __name__ == "__main__":
    main()