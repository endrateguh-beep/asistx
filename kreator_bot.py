import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import google.generativeai as genai
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters

# --- KONFIGURASI ENVIRONMENT ---
# Data ini diambil dari menu Environment Variables di Render
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
MY_TELEGRAM_ID = os.getenv("MY_TELEGRAM_ID")

# Inisialisasi Gemini
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- WEB SERVER MINIMALIS (HEALTH CHECK) ---
# Render butuh port yang terbuka agar tidak dianggap gagal deploy
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot Twitter Kreator Aktif!")

def run_health_check():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

# --- FUNGSI OTOMATIS KIRIM IDE (SETIAP 14 MENIT) ---
async def kirim_ide_otomatis(context: ContextTypes.DEFAULT_TYPE):
    try:
        prompt_ide = (
            "Berikan 1 ide topik konten Twitter yang sangat spesifik tentang Teknologi, "
            "Automasi Python, atau Finansial. Sertakan satu kalimat alasan kenapa ini menarik. "
            "Gunakan gaya bahasa santai ala warga Twitter (X) Indonesia."
        )
        response = model.generate_content(prompt_ide)
        
        # Kirim ke ID Telegram kamu secara otomatis
        await context.bot.send_message(
            chat_id=MY_TELEGRAM_ID, 
            text=f"🔔 **Inspirasi Menit ke-14:**\n\n{response.text}\n\n"
                 f"_Ketik topik apa saja untuk saya buatkan thread-nya!_"
        )
    except Exception as e:
        logging.error(f"Gagal kirim ide: {e}")

# --- HANDLER PESAN ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Bot Twitter Kreator Aktif!\n\n"
        "Skenario: Setiap 14 menit saya akan kirim ide ke sini. "
        "Jika kamu punya topik sendiri, langsung kirim saja, saya buatkan thread-nya!"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    await update.message.reply_text(f"⏳ Sedang menyusun thread menarik tentang: '{user_input}'...")

    prompt_thread = (
        f"Buatkan thread Twitter (X) 5-7 tweet dari topik: '{user_input}'.\n"
        "Gunakan gaya bahasa santai, edukatif, beri hook di tweet pertama, dan akhiri dengan CTA."
    )

    try:
        response = model.generate_content(prompt_thread)
        await update.message.reply_text(response.text)
    except Exception as e:
        await update.message.reply_text(f"Terjadi kesalahan: {e}")

# --- MAIN PROGRAM ---
if __name__ == '__main__':
    # Jalankan Health Check di background thread
    threading.Thread(target=run_health_check, daemon=True).start()
    
    # Bangun Aplikasi Bot
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Setup Job Queue untuk kirim ide tiap 14 menit (840 detik)
    job_queue = app.job_queue
    job_queue.run_repeating(kirim_ide_otomatis, interval=840, first=10)
    
    # Daftarkan Handlers
    app.add_handler(CommandHandler('start', start))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    
    print("Bot berjalan...")
    app.run_polling()