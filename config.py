import os

# Bot configuration
BOT_TOKEN = os.getenv("BOT_TOKEN",
                      "8283369012:AAEwF_fuJsg83we0ZenR6xtjDMa2j71XFBg")
CHANNEL_ID = -1002970823092
CHANNEL_LINK = "https://t.me/+Wk0o0EGVFps4ZjBk"

# Messages in Italian
MESSAGES = {
    "not_subscribed": "❎ Per utilizzare il bot unisciti a questi canali:",
    "welcome": "Utente Anonimo, benvenuto nel bot",
    "checking": "Controllo iscrizione...",
    "error": "Si è verificato un errore. Riprova più tardi."
}

# Button labels
BUTTONS = {
    "channel": "1️⃣ Canale",
    "refresh": "♻️ Aggiorna",
    "new_chat": "✅ Nuova Chat",
    "profile": "👤 Profilo",
    "buy_credits": "🪙 Compra crediti"
}
