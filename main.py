#!/usr/bin/env python3
"""
Telegram Bot for Channel Membership Management
Manages user access based on channel subscription with Italian interface
"""

import telebot
from telebot import types
import time
import logging
import random
import string
import os
from config import BOT_TOKEN, CHANNEL_ID, CHANNEL_LINK, MESSAGES, BUTTONS

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize bot
bot = telebot.TeleBot(BOT_TOKEN)

# Database file for users
DATABASE_FILE = "users_database.txt"

# Admin user IDs
ADMIN_IDS = [7517832119, 7408188866, 7839114402]

def generate_user_id():
    """
    Generate a unique 5-character alphanumeric ID
    """
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))

def load_user_database():
    """
    Load users from database file
    Returns dictionary with user_id as key and user data as value
    """
    users = {}
    if os.path.exists(DATABASE_FILE):
        try:
            with open(DATABASE_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and '|' in line:
                        parts = line.split('|')
                        if len(parts) >= 3:
                            telegram_id = int(parts[0])
                            unique_id = parts[1]
                            credits = int(parts[2])
                            city = parts[3] if len(parts) > 3 else "non selezionata"
                            users[telegram_id] = {'unique_id': unique_id, 'credits': credits, 'city': city}
        except Exception as e:
            logger.error(f"Error loading database: {e}")
    return users

def save_user_to_database(telegram_id, unique_id, credits, city="non selezionata"):
    """
    Save or update user in database file
    """
    try:
        users = load_user_database()
        # Preserve existing city if not provided
        if telegram_id in users and city == "non selezionata":
            city = users[telegram_id].get('city', "non selezionata")
        users[telegram_id] = {'unique_id': unique_id, 'credits': credits, 'city': city}
        
        with open(DATABASE_FILE, 'w', encoding='utf-8') as f:
            for t_id, data in users.items():
                f.write(f"{t_id}|{data['unique_id']}|{data['credits']}|{data['city']}\n")
    except Exception as e:
        logger.error(f"Error saving to database: {e}")

def get_or_create_user(telegram_id):
    """
    Get user data or create new user if doesn't exist
    """
    users = load_user_database()
    if telegram_id in users:
        user_data = users[telegram_id]
        return user_data['unique_id'], user_data['credits'], user_data.get('city', "non selezionata")
    else:
        # Create new user with unique ID and 0 credits
        unique_id = generate_user_id()
        # Ensure unique ID is actually unique
        while any(data['unique_id'] == unique_id for data in users.values()):
            unique_id = generate_user_id()
        
        save_user_to_database(telegram_id, unique_id, 0, "non selezionata")
        return unique_id, 0, "non selezionata"

def find_user_by_unique_id(unique_id):
    """
    Find user by their unique ID, returns telegram_id, credits and city
    """
    users = load_user_database()
    for telegram_id, data in users.items():
        if data['unique_id'] == unique_id:
            return telegram_id, data['credits'], data.get('city', "non selezionata")
    return None, None, None

def is_admin(user_id):
    """
    Check if user is an admin
    """
    return user_id in ADMIN_IDS

def check_channel_membership(user_id):
    """
    Check if user is subscribed to the required channel
    Returns True if subscribed, False otherwise
    """
    try:
        member = bot.get_chat_member(CHANNEL_ID, user_id)
        # User is considered subscribed if they are member, administrator, or creator
        return member.status in ['member', 'administrator', 'creator']
    except Exception as e:
        logger.error(f"Error checking membership for user {user_id}: {e}")
        return False

def create_subscription_keyboard():
    """
    Create inline keyboard with channel link and refresh button
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    # Channel button with direct link
    channel_btn = types.InlineKeyboardButton(
        text=BUTTONS["channel"],
        url=CHANNEL_LINK
    )
    
    # Refresh button with callback data
    refresh_btn = types.InlineKeyboardButton(
        text=BUTTONS["refresh"],
        callback_data="refresh_membership"
    )
    
    keyboard.add(channel_btn)
    keyboard.add(refresh_btn)
    
    return keyboard

def send_subscription_prompt(chat_id):
    """
    Send message prompting user to subscribe to channel
    """
    try:
        keyboard = create_subscription_keyboard()
        bot.send_message(
            chat_id=chat_id,
            text=MESSAGES["not_subscribed"],
            reply_markup=keyboard
        )
    except Exception as e:
        logger.error(f"Error sending subscription prompt to {chat_id}: {e}")

def create_main_keyboard():
    """
    Create main menu keyboard for subscribed users
    """
    keyboard = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    
    # First row - two buttons
    keyboard.add(BUTTONS["new_chat"], BUTTONS["profile"])
    
    # Second row - one button
    keyboard.add(BUTTONS["buy_credits"])
    
    return keyboard

def send_welcome_message(chat_id):
    """
    Send welcome message to subscribed users with main menu
    """
    try:
        keyboard = create_main_keyboard()
        bot.send_message(
            chat_id=chat_id,
            text=MESSAGES["welcome"],
            reply_markup=keyboard
        )
    except Exception as e:
        logger.error(f"Error sending welcome message to {chat_id}: {e}")

@bot.message_handler(commands=['start'])
def handle_start(message):
    """
    Handle /start command - check subscription and respond accordingly
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    logger.info(f"User {user_id} started the bot")
    
    # Check if user is subscribed to the channel
    if check_channel_membership(user_id):
        send_welcome_message(chat_id)
    else:
        send_subscription_prompt(chat_id)


@bot.callback_query_handler(func=lambda call: call.data == "refresh_membership")
def handle_refresh_callback(call):
    """
    Handle refresh button callback - recheck membership status
    """
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    
    logger.info(f"User {user_id} clicked refresh button")
    
    try:
        # Answer callback query to stop loading indicator
        bot.answer_callback_query(call.id, MESSAGES["checking"])
        
        # Check current membership status
        if check_channel_membership(user_id):
            # User is now subscribed - delete old message and send welcome
            bot.delete_message(chat_id, message_id)
            send_welcome_message(chat_id)
        else:
            # User still not subscribed - update callback response
            bot.answer_callback_query(
                call.id,
                "❌ Non sei ancora iscritto al canale",
                show_alert=True
            )
    except Exception as e:
        logger.error(f"Error handling refresh callback for user {user_id}: {e}")
        bot.answer_callback_query(call.id, MESSAGES["error"])

def send_pricing_menu(chat_id):
    """
    Send pricing menu with photo and buttons
    """
    try:
        # Create pricing message
        pricing_text = """Scegli il tuo piano:

🔹 Piano Base
100 Crediti - 59€

🔥 Piano Classico (più venduto)
500 Crediti - 169€

👑 Piano Premium
1000 Crediti - 289€"""
        
        # Create inline keyboard with pricing plans
        keyboard = types.InlineKeyboardMarkup()
        
        piano_base_btn = types.InlineKeyboardButton(
            text="Piano Base",
            url="https://t.me/KataraDeana?text=Ciao,%20sono%20interessato%20al%20piano%20base."
        )
        piano_classico_btn = types.InlineKeyboardButton(
            text="🔥 Piano Classico",
            url="https://t.me/KataraDeana?text=Ciao,%20sono%20interessato%20al%20piano%20classico."
        )
        piano_elite_btn = types.InlineKeyboardButton(
            text="👑 Piano Premium",
            url="https://t.me/KataraDeana?text=Ciao,%20sono%20interessato%20al%20piano%20premium."
        )
        
        keyboard.add(piano_base_btn)
        keyboard.add(piano_classico_btn)
        keyboard.add(piano_elite_btn)
        
        # Send photo with pricing text and buttons
        bot.send_photo(
            chat_id=chat_id,
            photo="https://i.imgur.com/kfIj7Ik.png",
            caption=pricing_text,
            reply_markup=keyboard
        )
    except Exception as e:
        logger.error(f"Error sending pricing menu to {chat_id}: {e}")

@bot.callback_query_handler(func=lambda call: call.data == "show_pricing")
def handle_show_pricing_callback(call):
    """
    Handle show pricing button callback from profile
    """
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    logger.info(f"User {user_id} clicked show pricing button from profile")
    
    try:
        bot.answer_callback_query(call.id, "Caricamento piani...")
        send_pricing_menu(chat_id)
    except Exception as e:
        logger.error(f"Error handling show pricing callback for user {user_id}: {e}")

@bot.callback_query_handler(func=lambda call: call.data == "select_city")
def handle_select_city_callback(call):
    """
    Handle select city button callback from profile
    """
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    logger.info(f"User {user_id} clicked select city button")
    
    try:
        bot.answer_callback_query(call.id, "Inserisci la tua città...")
        bot.send_message(chat_id, "📍 Inserisci il nome della tua citta'")
        
        # Set user state to expect city input
        bot.register_next_step_handler(call.message, process_city_input, user_id)
    except Exception as e:
        logger.error(f"Error handling select city callback for user {user_id}: {e}")

def get_italian_cities():
    """
    Returns a set of valid Italian cities (major cities and provincial capitals)
    """
    return {
        # Capoluoghi di regione e province principali
        'roma', 'milano', 'napoli', 'torino', 'palermo', 'genova', 'bologna', 'firenze', 'bari', 'catania',
        'venezia', 'verona', 'messina', 'padova', 'trieste', 'taranto', 'brescia', 'parma', 'prato', 'modena',
        'reggio calabria', 'reggio emilia', 'perugia', 'livorno', 'ravenna', 'cagliari', 'foggia', 'rimini',
        'salerno', 'ferrara', 'sassari', 'latina', 'giugliano in campania', 'monza', 'siracusa', 'pescara',
        'bergamo', 'forlì', 'trento', 'vicenza', 'terni', 'bolzano', 'novara', 'piacenza', 'ancona', 'andria',
        'arezzo', 'udine', 'cesena', 'lecce', 'pesaro', 'barletta', 'alessandria', 'como', 'pistoia', 'pavia',
        'treviso', 'catanzaro', 'caserta', 'brindisi', 'grosseto', 'asti', 'varese', 'cremona', 'cosenza',
        'vigevano', 'trapani', 'crotone', 'potenza', 'viterbo', 'vercelli', 'cuneo', 'caltanissetta', 'agrigento',
        'matera', 'enna', 'ragusa', 'l\'aquila', 'chieti', 'teramo', 'pescara', 'campobasso', 'isernia',
        'benevento', 'avellino', 'caserta', 'frosinone', 'rieti', 'viterbo', 'tivoli', 'guidonia montecelio',
        'fiumicino', 'pomezia', 'aprilia', 'velletri', 'civitavecchia', 'anzio', 'nettuno', 'marino', 'frascati',
        'genzano di roma', 'albano laziale', 'monterotondo', 'mentana', 'fonte nuova', 'riano', 'fiano romano',
        # Aggiungere altre città importanti
        'aosta', 'pordenone', 'gorizia', 'imperia', 'savona', 'la spezia', 'massa', 'carrara', 'lucca', 'siena',
        'grosseto', 'terni', 'rieti', 'viterbo', 'latina', 'frosinone', 'isernia', 'campobasso', 'teramo',
        'pescara', 'chieti', 'l\'aquila', 'potenza', 'matera', 'cosenza', 'catanzaro', 'reggio calabria',
        'crotone', 'vibo valentia', 'trapani', 'palermo', 'messina', 'agrigento', 'caltanissetta', 'enna',
        'catania', 'ragusa', 'siracusa', 'cagliari', 'sassari', 'nuoro', 'oristano', 'carbonia', 'iglesias',
        'olbia', 'tempio pausania'
    }

def process_city_input(message, user_id):
    """
    Process city input from user - validate that it's a real Italian city
    """
    chat_id = message.chat.id
    city_name = message.text.strip()
    
    try:
        if not city_name:
            bot.send_message(chat_id, "❌ Nome città non valido. Riprova.")
            return
        
        # Basic validation - city name should be alphabetic and reasonable length
        if len(city_name) < 2 or len(city_name) > 50:
            bot.send_message(chat_id, "❌ Nome città non valido. Inserisci una città italiana valida.")
            return
        
        # Normalize city name for comparison
        normalized_city = city_name.lower().strip()
        italian_cities = get_italian_cities()
        
        # Check if the city is in our list of valid Italian cities
        if normalized_city not in italian_cities:
            bot.send_message(chat_id, "❌ Città non trovata. Inserisci una città italiana valida (es: Roma, Milano, Napoli).")
            return
        
        # Get current user data
        unique_id, credits, _ = get_or_create_user(user_id)
        
        # Update user with new city (properly capitalized)
        proper_city_name = city_name.title()
        save_user_to_database(user_id, unique_id, credits, proper_city_name)
        
        bot.send_message(chat_id, f"✅ Città aggiornata: {proper_city_name}")
        
        logger.info(f"User {user_id} updated city to: {proper_city_name}")
        
    except Exception as e:
        logger.error(f"Error processing city input for user {user_id}: {e}")
        bot.send_message(chat_id, "❌ Errore durante l'aggiornamento della città.")



@bot.message_handler(func=lambda message: message.text == BUTTONS["new_chat"])
def handle_new_chat_message(message):
    """
    Handle new chat button from keyboard
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    logger.info(f"User {user_id} clicked new chat button")
    
    try:
        if check_channel_membership(user_id):
            bot.send_message(chat_id, "Funzione in sviluppo")
        else:
            send_subscription_prompt(chat_id)
    except Exception as e:
        logger.error(f"Error handling new chat message for user {user_id}: {e}")

@bot.message_handler(func=lambda message: message.text == BUTTONS["profile"])
def handle_profile_message(message):
    """
    Handle profile button from keyboard - show user profile
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    logger.info(f"User {user_id} clicked profile button")
    
    try:
        if check_channel_membership(user_id):
            # Get or create user profile
            unique_id, credits, city = get_or_create_user(user_id)
            
            # Create profile message
            profile_text = f"""👤 Nome Utente: {unique_id}
🪙 Crediti: {credits} crediti
❓ Citta' {city}

Selezionare se si vogliono trovare persone della propria citta'"""
            
            # Create inline keyboard with buy credits and select city buttons
            keyboard = types.InlineKeyboardMarkup()
            buy_credits_btn = types.InlineKeyboardButton(
                text="💰 Acquista Crediti",
                callback_data="show_pricing"
            )
            select_city_btn = types.InlineKeyboardButton(
                text="📍 Seleziona Citta'",
                callback_data="select_city"
            )
            keyboard.add(buy_credits_btn)
            keyboard.add(select_city_btn)
            
            bot.send_message(
                chat_id=chat_id,
                text=profile_text,
                reply_markup=keyboard
            )
        else:
            send_subscription_prompt(chat_id)
    except Exception as e:
        logger.error(f"Error handling profile message for user {user_id}: {e}")

@bot.message_handler(func=lambda message: message.text == BUTTONS["buy_credits"])
def handle_buy_credits_message(message):
    """
    Handle buy credits button from keyboard - show pricing plans
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    logger.info(f"User {user_id} clicked buy credits button")
    
    try:
        if check_channel_membership(user_id):
            send_pricing_menu(chat_id)
        else:
            send_subscription_prompt(chat_id)
    except Exception as e:
        logger.error(f"Error handling buy credits message for user {user_id}: {e}")

@bot.message_handler(commands=['ricarica'])
def handle_recharge_command(message):
    """
    Handle /ricarica command - Admin only
    Usage: /ricarica <amount> <unique_id>
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    logger.info(f"User {user_id} used /ricarica command")
    
    try:
        if not is_admin(user_id):
            bot.send_message(chat_id, "❌ Non hai i permessi per usare questo comando.")
            return
        
        # Parse command arguments
        command_parts = message.text.split()
        if len(command_parts) != 3:
            bot.send_message(chat_id, "❌ Uso corretto: /ricarica <quantità> <codice_univoco>")
            return
        
        try:
            amount = int(command_parts[1])
            unique_id = command_parts[2].upper()
        except ValueError:
            bot.send_message(chat_id, "❌ La quantità deve essere un numero valido.")
            return
        
        if amount < 0:
            bot.send_message(chat_id, "❌ La quantità non può essere negativa.")
            return
        
        # Find user by unique ID
        target_telegram_id, current_credits, current_city = find_user_by_unique_id(unique_id)
        
        if target_telegram_id is None or current_credits is None:
            bot.send_message(chat_id, f"❌ Utente con codice {unique_id} non trovato.")
            return
        
        # Set total credits (not add)
        new_credits = amount
        save_user_to_database(target_telegram_id, unique_id, new_credits, current_city)
        
        # Confirm to admin
        bot.send_message(
            chat_id, 
            f"✅ Crediti dell'utente {unique_id} impostati a {new_credits}.\nCrediti precedenti: {current_credits}"
        )
        
        # Notify the user about credit change
        try:
            bot.send_message(
                target_telegram_id,
                f"✅ I tuoi crediti sono stati impostati a {new_credits}."
            )
        except Exception as notify_error:
            logger.error(f"Could not notify user {target_telegram_id}: {notify_error}")
            bot.send_message(chat_id, "⚠️ Crediti aggiunti ma impossibile notificare l'utente.")
        
    except Exception as e:
        logger.error(f"Error in /ricarica command: {e}")
        bot.send_message(chat_id, "❌ Errore durante l'esecuzione del comando.")

@bot.message_handler(commands=['info'])
def handle_info_command(message):
    """
    Handle /info command - Admin only
    Usage: /info <unique_id>
    """
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    logger.info(f"User {user_id} used /info command")
    
    try:
        if not is_admin(user_id):
            bot.send_message(chat_id, "❌ Non hai i permessi per usare questo comando.")
            return
        
        # Parse command arguments
        command_parts = message.text.split()
        if len(command_parts) != 2:
            bot.send_message(chat_id, "❌ Uso corretto: /info <codice_univoco>")
            return
        
        unique_id = command_parts[1].upper()
        
        # Find user by unique ID
        target_telegram_id, credits, city = find_user_by_unique_id(unique_id)
        
        if target_telegram_id is None:
            bot.send_message(chat_id, f"❌ Utente con codice {unique_id} non trovato.")
            return
        
        # Send user info
        info_text = f"🔢 Codice Utente: {unique_id}\n🪙 Crediti: {credits}\n📍 Città: {city}"
        bot.send_message(chat_id, info_text)
        
    except Exception as e:
        logger.error(f"Error in /info command: {e}")
        bot.send_message(chat_id, "❌ Errore durante l'esecuzione del comando.")

@bot.chat_join_request_handler()
def handle_join_request(join_request):
    """
    Automatically approve join requests to the channel
    """
    try:
        chat_id = join_request.chat.id
        user_id = join_request.from_user.id
        
        # Only handle requests for our specific channel
        if chat_id == CHANNEL_ID:
            logger.info(f"Auto-approving join request from user {user_id}")
            bot.approve_chat_join_request(chat_id, user_id)
    except Exception as e:
        logger.error(f"Error approving join request: {e}")

def main():
    """
    Main function to start the bot
    """
    logger.info("Starting Telegram bot...")
    
    try:
        # Test bot token by getting bot info
        bot_info = bot.get_me()
        logger.info(f"Bot started successfully: @{bot_info.username}")
        
        # Start polling for messages
        bot.infinity_polling(
            timeout=60,
            long_polling_timeout=60,
            none_stop=True
        )
    except Exception as e:
        logger.error(f"Error starting bot: {e}")
        raise

if __name__ == "__main__":
    main()
