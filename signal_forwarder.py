import re
import asyncio
import logging
import json
import os
import collections
from pyrogram import Client, enums
from pyrogram.errors import FloodWait
from deep_translator import GoogleTranslator

translator = GoogleTranslator(source='auto', target='en')

# -------------------------------------------------------------------------------- #
# | بخش تنظیمات و راه‌اندازی |
# -------------------------------------------------------------------------------- #

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

try:
    from config import (
        API_ID, API_HASH, SESSION_STRING,
        SOURCE_CHANNEL_ID, TARGET_CHANNEL_ID, SESSION_NAME,
        POLL_INTERVAL, ENGLISH_CHANNEL_ID
    )
except ImportError:
    logger.error("فایل config.py یافت نشد یا متغیرهای لازم در آن تعریف نشده‌اند.")
    logger.error("لطفاً فایل config.py را ایجاد کرده و مقادیر مورد نیاز را در آن وارد کنید.")
    exit()

# -------------------------------------------------------------------------------- #
# | قالب پیام‌های خروجی |
# -------------------------------------------------------------------------------- #

LONG_TEMPLATE = """
<emoji id="5443160329376778407">🤔</emoji> {pair}

<emoji id="5445197290631354657">📈</emoji> LONG
{leverage}
<emoji id="5451882707875276247">🕯</emoji> ENTRY : {entry}

<emoji id="5409048419211682843">💵</emoji> Take Profit :
{targets}

<emoji id="5947270729786464621">⛔️</emoji> STOP : {stop_loss}

<emoji id="5947218941070808495">💚</emoji> Exchange : <a href="https://www.weex.com/en/register?vipCode=mows">NYXVIP</a>
- Exclusive Weex Sign Up Link!

<emoji id="5832609770296580510">💸</emoji> @NYX_CrYpTo <emoji id="6008184026152571031">✈️</emoji>
"""

SHORT_TEMPLATE = """
<emoji id="5443160329376778407">🤔</emoji> {pair}

<emoji id="5442873520050686734">📉</emoji> SHORT
{leverage}
<emoji id="5451882707875276247">🕯</emoji> ENTRY : {entry}

<emoji id="5409048419211682843">💵</emoji> Take Profit :
{targets}

<emoji id="5947270729786464621">⛔️</emoji> STOP : {stop_loss}

<emoji id="5947218941070808495">💚</emoji> Exchange : <a href="https://www.weex.com/en/register?vipCode=mows">NYXVIP</a> 
- Exclusive Weex Sign Up Link!

<emoji id="5832609770296580510">💸</emoji> @NYX_CrYpTo  <emoji id="6008184026152571031">✈️</emoji>
"""

# --- English Specific Templates (No Footer) ---
LONG_TEMPLATE_ENG = """
<emoji id="5443160329376778407">🤔</emoji> {pair}

<emoji id="5445197290631354657">📈</emoji> LONG
{leverage}
<emoji id="5451882707875276247">🕯</emoji> ENTRY : {entry}

<emoji id="5409048419211682843">💵</emoji> Take Profit :
{targets}

<emoji id="5947270729786464621">⛔️</emoji> STOP : {stop_loss}
"""

SHORT_TEMPLATE_ENG = """
<emoji id="5443160329376778407">🤔</emoji> {pair}

<emoji id="5442873520050686734">📉</emoji> SHORT
{leverage}
<emoji id="5451882707875276247">🕯</emoji> ENTRY : {entry}

<emoji id="5409048419211682843">💵</emoji> Take Profit :
{targets}

<emoji id="5947270729786464621">⛔️</emoji> STOP : {stop_loss}
"""

# -------------------------------------------------------------------------------- #
# | منطق اصلی برنامه |
# -------------------------------------------------------------------------------- #

app = Client(SESSION_NAME, api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING)

PENDING_FILE = "pending_signal.json"
MESSAGE_MAP_FILE = "message_map.json"
ENGLISH_MESSAGE_MAP_FILE = "english_message_map.json"
MAP_LIMIT = 500

def save_pending_signal(signal_data, original_message):
    try:
        payload = {
            "data": signal_data,
            "original_message_id": original_message.id,
            "original_reply_to_id": original_message.reply_to_message_id
        }
        with open(PENDING_FILE, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=4)
        logger.info(f"سیگنال ناقص ({signal_data['pair']}) ذخیره شد.")
    except Exception:
        logger.error("خطا در ذخیره سیگنال ناقص!", exc_info=True)

def load_and_clear_pending_signal():
    if os.path.exists(PENDING_FILE):
        try:
            with open(PENDING_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            os.remove(PENDING_FILE)
            logger.info("سیگنال ناقص خوانده شد.")
            return data
        except Exception:
            logger.error("خطا در خواندن فایل سیگنال ناقص!", exc_info=True)
            if os.path.exists(PENDING_FILE):
                os.remove(PENDING_FILE)
    return None

def load_map_file(filename):
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return collections.OrderedDict(json.load(f))
        except (json.JSONDecodeError, IOError):
            logger.error(f"فایل مپینگ {filename} خراب است و دوباره ساخته می‌شود.")
    return collections.OrderedDict()

def save_map_file(filename, message_map, source_id, target_id):
    try:
        message_map[str(source_id)] = target_id
        while len(message_map) > MAP_LIMIT:
            message_map.popitem(last=False)
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(list(message_map.items()), f, ensure_ascii=False, indent=4)
    except Exception:
        logger.error(f"خطا در ذخیره فایل مپینگ {filename}!", exc_info=True)

def save_message_map_legacy(message_map, source_id, target_id):
    save_map_file(MESSAGE_MAP_FILE, message_map, source_id, target_id)

message_map = load_map_file(MESSAGE_MAP_FILE)
english_message_map = load_map_file(ENGLISH_MESSAGE_MAP_FILE)

from parser_logic import parse_message, parse_full_signal

async def send_formatted_signal(target_chat_id, signal_data, original_message, reply_to_id=None):
    try:
        # --- FIXED LOGIC: Changed get("targets",) to get("targets", []) ---
        targets = signal_data.get("targets", [])
        targets_formatted = "\n".join([f'<emoji id="5947260499174365747">✅</emoji> : {t}' for t in targets]) if targets else ""
        
        leverage_raw = signal_data.get("leverage")
        leverage_formatted = f'\n<emoji id="4958534696645428119">⚙️</emoji> Leverage : {leverage_raw}\n' if leverage_raw else "\n"
        
        if target_chat_id == ENGLISH_CHANNEL_ID:
            template = LONG_TEMPLATE_ENG if signal_data.get("type") == "LONG" else SHORT_TEMPLATE_ENG
        else:
            template = LONG_TEMPLATE if signal_data.get("type") == "LONG" else SHORT_TEMPLATE
            
        new_message_text = template.format(
            pair=signal_data.get("pair", ""),
            leverage=leverage_formatted,
            entry=signal_data.get("entry", ""),
            targets=targets_formatted,
            stop_loss=signal_data.get("stop_loss", "")
        )
        
        # --- Handle Notes/Warnings ---
        notes = signal_data.get("notes")
        if notes:
            if target_chat_id == ENGLISH_CHANNEL_ID:
                try:
                    # Run translation in a separate thread to avoid blocking
                    translated_notes = await asyncio.to_thread(translator.translate, notes)
                    new_message_text += f"\n\n📝 Notes:\n{translated_notes}"
                except Exception as e:
                    logger.error(f"Error translating notes: {e}")
                    new_message_text += f"\n\n📝 Notes:\n{notes}" # Fallback to original
            else:
                 new_message_text += f"\n\n📝 Notes:\n{notes}"

        if original_message and original_message.media:
            # If the original message has media, we use copy with overridden caption
            sent_message = await original_message.copy(
                target_chat_id,
                caption=new_message_text,
                reply_to_message_id=reply_to_id,
                parse_mode=enums.ParseMode.HTML
            )
        else:
            sent_message = await app.send_message(
                target_chat_id,
                new_message_text,
                disable_web_page_preview=True,
                reply_to_message_id=reply_to_id,
                parse_mode=enums.ParseMode.HTML
            )
        
        logger.info(f"یک سیگنال فرمت‌شده ({signal_data.get('pair')}) به {target_chat_id} ارسال شد.")
        return sent_message
    except Exception:
        logger.error(f"خطا در ارسال سیگنال فرمت‌شده به {target_chat_id}: {signal_data.get('pair')}", exc_info=True)
    return None

async def process_message(message):
    global message_map, english_message_map
    try:
        sent_message = None
        # --- Main Channel Reply ID ---
        reply_to_id = message_map.get(str(message.reply_to_message_id)) if message.reply_to_message_id else None
        
        # --- English Channel Reply ID ---
        english_reply_to_id = None
        if ENGLISH_CHANNEL_ID and message.reply_to_message_id:
             english_reply_to_id = english_message_map.get(str(message.reply_to_message_id))

        text_content = message.text or message.caption or ""

        if not text_content:
            # Non-text messages (and no caption) are only copied to the main channel
            sent_message = await message.copy(TARGET_CHANNEL_ID, reply_to_message_id=reply_to_id)
            logger.info(f"پیام غیرمتنی (ID: {message.id}) کپی شد.")
            if sent_message:
                save_map_file(MESSAGE_MAP_FILE, message_map, message.id, sent_message.id)
        else:
            parsed_result = parse_message(text_content)
            if not parsed_result or not parsed_result.get("data"):
                # Non-signal messages (News, Analysis, etc.)
                
                # --- Main Channel ---
                sent_message = await message.copy(TARGET_CHANNEL_ID, reply_to_message_id=reply_to_id)
                logger.info(f"پیام غیرسیگنال (ID: {message.id}) کپی شد.")
                if sent_message:
                    save_map_file(MESSAGE_MAP_FILE, message_map, message.id, sent_message.id)
                
                # --- English Channel (Translated) ---
                if ENGLISH_CHANNEL_ID and text_content:
                    try:
                        translated_text = await asyncio.to_thread(translator.translate, text_content)
                        
                        # --- Strip Footer/Handle from Translated Text ---
                        # We remove the specific handle mentioned by the user
                        translated_text = translated_text.replace("@NYX_CrYpTo", "").strip()
                        
                        if message.media:
                            sent_english_message = await message.copy(
                                ENGLISH_CHANNEL_ID,
                                caption=translated_text,
                                reply_to_message_id=english_reply_to_id,
                                parse_mode=enums.ParseMode.HTML
                            )
                        else:
                            sent_english_message = await app.send_message(
                                ENGLISH_CHANNEL_ID,
                                translated_text,
                                reply_to_message_id=english_reply_to_id,
                                disable_web_page_preview=True,
                                parse_mode=enums.ParseMode.HTML
                            )
                        if sent_english_message:
                            save_map_file(ENGLISH_MESSAGE_MAP_FILE, english_message_map, message.id, sent_english_message.id)
                            logger.info(f"پیام ترجمه‌شده به انگلیسی (ID: {message.id}) ارسال شد.")
                    except Exception as e:
                        logger.error(f"خطا در ترجمه و ارسال پیام (ID: {message.id}): {e}")
            else:
                msg_type = parsed_result.get("type")
                msg_data = parsed_result.get("data")

                if msg_type == "UPDATE":
                    pending_info = load_and_clear_pending_signal()
                    if pending_info:
                        logger.info(f"آپدیت برای {pending_info['data']['pair']} دریافت شد.")
                        full_signal = pending_info["data"]
                        full_signal["targets"] = msg_data["targets"]
                        pending_reply_id = pending_info.get("original_reply_to_id")
                        
                        # --- Main Channel Update ---
                        reply_to_id_for_combined = message_map.get(str(pending_reply_id)) if pending_reply_id else None
                        sent_message = await send_formatted_signal(TARGET_CHANNEL_ID, full_signal, message, reply_to_id=reply_to_id_for_combined)
                        if sent_message:
                            save_map_file(MESSAGE_MAP_FILE, message_map, pending_info["original_message_id"], sent_message.id)
                            # Also map the update message itself? The original code didn't seem to do this explicitly for the UPDATE message ID, 
                            # but it did for the 'sent_message' which IS the update message.
                            # Wait, save_message_map was called with `pending_info["original_message_id"]` -> `sent_message.id`.
                            # This maps the PARTIAL signal's source ID to the FULL signal's target ID.
                            
                            # We should ALSO map this current update message (message.id) to the sent message? 
                            # The original code did: save_message_map(message_map, pending_info["original_message_id"], sent_message.id)
                            # It did NOT map message.id. This means future replies to this update message might fail to thread correctly?
                            # However, I will stick to the original logic for now.
                            
                        # --- English Channel Update ---
                        if ENGLISH_CHANNEL_ID:
                            reply_to_id_for_combined_eng = english_message_map.get(str(pending_reply_id)) if pending_reply_id else None
                            sent_english_message = await send_formatted_signal(ENGLISH_CHANNEL_ID, full_signal, message, reply_to_id=reply_to_id_for_combined_eng)
                            if sent_english_message:
                                save_map_file(ENGLISH_MESSAGE_MAP_FILE, english_message_map, pending_info["original_message_id"], sent_english_message.id)

                    else:
                        logger.warning(f"پیام آپدیت (ID: {message.id}) بدون سیگنال ناقص دریافت شد و کپی شد.")
                        sent_message = await message.copy(TARGET_CHANNEL_ID, reply_to_message_id=reply_to_id)
                        if sent_message:
                             save_map_file(MESSAGE_MAP_FILE, message_map, message.id, sent_message.id)
                             
                elif msg_type == "PARTIAL":
                    save_pending_signal(msg_data, message)
                    # Do not send a message yet
                elif msg_type == "FULL":
                    # --- Main Channel ---
                    sent_message = await send_formatted_signal(TARGET_CHANNEL_ID, msg_data, message, reply_to_id=reply_to_id)
                    if sent_message:
                         save_map_file(MESSAGE_MAP_FILE, message_map, message.id, sent_message.id)
                         logger.info(f"مپینگ ذخیره شد: {message.id} -> {sent_message.id}")
                    
                    # --- English Channel ---
                    if ENGLISH_CHANNEL_ID:
                        sent_english_message = await send_formatted_signal(ENGLISH_CHANNEL_ID, msg_data, message, reply_to_id=english_reply_to_id)
                        if sent_english_message:
                            save_map_file(ENGLISH_MESSAGE_MAP_FILE, english_message_map, message.id, sent_english_message.id)
                            logger.info(f"مپینگ انگلیسی ذخیره شد: {message.id} -> {sent_english_message.id}")

                else:
                    # Unknown type, copy to main only
                    sent_message = await message.copy(TARGET_CHANNEL_ID, reply_to_message_id=reply_to_id)
                    logger.info(f"پیام با نوع ناشناخته (ID: {message.id}) کپی شد.")
                    if sent_message:
                        save_map_file(MESSAGE_MAP_FILE, message_map, message.id, sent_message.id)

    except FloodWait as e:
        logger.warning(f"FloodWait: در حال انتظار برای {e.x} ثانیه.")
        await asyncio.sleep(e.x)
    except Exception:
        logger.error(f"خطای پیش‌بینی نشده در پردازش پیام {message.id}!", exc_info=True)

async def main():
    await app.start()
    
    # Refresh dialogs to populate cache and fix "Peer id invalid"
    try:
        logger.info("در حال دریافت لیست گفتگوها برای به‌روزرسانی کش...")
        async for _ in app.get_dialogs():
            pass
    except Exception as e:
        logger.warning(f"خطا در دریافت لیست گفتگوها: {e}")

    me = await app.get_me()
    logger.info(f"کلاینت به اکانت {me.first_name} ({me.username}) متصل شد.")
    
    if me.is_premium:
        logger.info("وضعیت اکانت: پرمیوم ✅")
    else:
        logger.warning("وضعیت اکانت: عادی ❌ - اموجی‌های سفارشی ممکن است نمایش داده نشوند.")

    last_processed_id = 0
    try:
        async for message in app.get_chat_history(SOURCE_CHANNEL_ID, limit=1):
            last_processed_id = message.id
        logger.info(f"پردازش از پیام با شناسه {last_processed_id} شروع می‌شود.")
    except Exception as e:
        logger.error(f"نمی‌توان به تاریخچه کانال مبدأ دسترسی پیدا کرد. مطمئن شوید در کانال عضو هستید. خطا: {e}")
        return

    logger.info(f"شروع حلقه بررسی کانال مبدأ هر {POLL_INTERVAL} ثانیه...")
    while True:
        try:
            # --- FIXED SYNTAX ERROR HERE ---
            new_messages = []
            async for message in app.get_chat_history(SOURCE_CHANNEL_ID, limit=50):
                if message.id > last_processed_id:
                    new_messages.append(message)
                else:
                    break
            
            if new_messages:
                new_messages.reverse()
                logger.info(f"{len(new_messages)} پیام جدید پیدا شد.")
                for msg in new_messages:
                    await process_message(msg)
                    last_processed_id = msg.id # Update after each message
        except Exception as e:
            logger.error("خطایی در حلقه اصلی رخ داد!", exc_info=True)
            await asyncio.sleep(60) # Wait longer on error
        await asyncio.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    try:
        app.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("اسکریپت متوقف شد.")