import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

class _AliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"M2M Bot is alive")
    def log_message(self, *args):
        pass

def _run_web():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), _AliveHandler).serve_forever()

threading.Thread(target=_run_web, daemon=True).start()
import asyncio
import logging
import re
import sys
import datetime
import time
import random
import os
import json
from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime as dt, timedelta

# ======================= EXPIRATION CHECK (FIXED - ALWAYS VALID) =======================
def check_expiration():
    print("=" * 50)
    print("✅ LICENSE VALID - Lifetime")
    print("=" * 50)
    return

check_expiration()

# ======================= DEPENDENCY CHECK =======================
try:
    from telethon import TelegramClient, events, Button
    from telethon.sessions import StringSession
    from telethon.errors import (
        SessionPasswordNeededError,
        FloodWaitError,
        UserAlreadyParticipantError,
        InviteRequestSentError
    )
    from telethon.tl.functions.messages import ImportChatInviteRequest, CheckChatInviteRequest
    from telethon.tl.functions.channels import JoinChannelRequest, LeaveChannelRequest, GetFullChannelRequest
    from telethon.tl.functions.phone import JoinGroupCallRequest, LeaveGroupCallRequest
    from telethon.tl.functions.account import UpdateStatusRequest
    from telethon.tl import functions
    from telethon.tl.types import DataJSON
    from motor.motor_asyncio import AsyncIOMotorClient
    from pymongo import MongoClient
except ImportError as e:
    print(f"❌ Missing dependencies: {e}")
    print("📦 Run: pip install telethon motor dnspython pymongo")
    sys.exit(1)

# ======================= CONFIGURATION =======================
API_ID = 27087461
API_HASH = "1430bbedfc1c1b4e0fdf012e64132b4c"
BOT_TOKEN = "9244210070:AAHGKx4zMKsWECdAbw-W3OAYkwv4Z23gE1k"

# ── Termux DNS fix ──────────────────────────────────────────────
try:
    import dns.resolver as _dns_resolver
    _dns_resolver.default_resolver = _dns_resolver.Resolver(configure=False)
    _dns_resolver.default_resolver.nameservers = ['8.8.8.8', '1.1.1.1']
except Exception:
    pass

MONGO_URI_SRV = "mongodb+srv://B2trader:B2trader682@b2trader.8r1mtlv.mongodb.net/tg_manager_bot?retryWrites=true&w=majority&appName=B2trade"
MONGO_URI_DIRECT = "mongodb://B2trader:B2trader682@ac-7efcy5p-shard-00-00.8r1mtlv.mongodb.net:27017,ac-7efcy5p-shard-00-01.8r1mtlv.mongodb.net:27017,ac-7efcy5p-shard-00-02.8r1mtlv.mongodb.net:27017/tg_manager_bot?ssl=true&replicaSet=atlas-ac-7efcy5p&authSource=admin&retryWrites=true&w=majority"

WELCOME_IMAGE = ""
SUPER_ADMIN_IDS = [6778441054]

# ======================= EXPIRATION (ASYNC) - FIXED =======================
async def check_bot_expiration():
    return True

# ======================= CONSTANTS =======================
ACCOUNTS_PER_PAGE = 5
OTP_KEYWORDS = ["code", "login", "verification", "رمز", "تأكيد", "otp", "verif", "confirm", "verification code"]

# ======================= GLOBAL STATE =======================
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

active_clients = {}
task_states = {}
account_pagination = {}
db_admin_list = []
db_user_list = []
SHUTDOWN = False

accounts_cache = []
accounts_cache_time = 0
twofa_cache = {}
devices_cache = {}
otp_cache = {}
VC_MONITORS = {}

# ======================= UNICODE STYLE CONVERTER =======================
SSB_UPPER = {chr(ord('A')+i): chr(0x1D5D4 + i) for i in range(26)}
SSB_LOWER = {chr(ord('a')+i): chr(0x1D5EE + i) for i in range(26)}
SSB_MAP = {**SSB_UPPER, **SSB_LOWER}

SMALLCAPS_MAP = {
    'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ғ', 'g': 'ɢ',
    'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ',
    'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 'ꜱ', 't': 'ᴛ', 'u': 'ᴜ',
    'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ',
    'A': 'ᴀ', 'B': 'ʙ', 'C': 'ᴄ', 'D': 'ᴅ', 'E': 'ᴇ', 'F': 'ғ', 'G': 'ɢ',
    'H': 'ʜ', 'I': 'ɪ', 'J': 'ᴊ', 'K': 'ᴋ', 'L': 'ʟ', 'M': 'ᴍ', 'N': 'ɴ',
    'O': 'ᴏ', 'P': 'ᴘ', 'Q': 'ǫ', 'R': 'ʀ', 'S': 'ꜱ', 'T': 'ᴛ', 'U': 'ᴜ',
    'V': 'ᴠ', 'W': 'ᴡ', 'X': 'x', 'Y': 'ʏ', 'Z': 'ᴢ'
}

def to_fancy_style(text: str) -> str:
    result_parts = []
    pattern = re.compile(r'([A-Za-z]+)|([^A-Za-z]+)')
    for match in pattern.finditer(text):
        word = match.group(1)
        non_word = match.group(2)
        if word:
            if len(word) == 1:
                converted = SSB_MAP.get(word, word)
            else:
                first = SSB_MAP.get(word[0], word[0])
                rest = ''.join(SMALLCAPS_MAP.get(ch, ch) for ch in word[1:])
                converted = first + rest
            result_parts.append(converted)
        else:
            result_parts.append(non_word)
    return ''.join(result_parts)

def fancy_button(text: str, data: bytes) -> Button:
    return Button.inline(to_fancy_style(text), data)

# ======================= MONGODB CONNECTION (TERMUX SAFE) =======================
def create_mongo_client():
    try:
        client = AsyncIOMotorClient(
            MONGO_URI_SRV,
            serverSelectionTimeoutMS=8000,
            connectTimeoutMS=10000,
            socketTimeoutMS=10000,
        )
        return client, "SRV"
    except Exception:
        pass
    try:
        client = AsyncIOMotorClient(
            MONGO_URI_DIRECT,
            serverSelectionTimeoutMS=8000,
            connectTimeoutMS=10000,
            socketTimeoutMS=10000,
            tls=True,
            tlsAllowInvalidCertificates=True,
        )
        return client, "DIRECT"
    except Exception as e:
        raise RuntimeError(f"Both MongoDB connection methods failed: {e}")

try:
    mongo_client, mongo_mode = create_mongo_client()
    db = mongo_client['tg_manager_bot']
    col_sessions    = db['sessions']
    col_history     = db['history']
    col_admins      = db['admins']
    col_users       = db['users']
    col_accounts_2fa = db['accounts_2fa']
    logger.info(f"✅ MongoDB client created (mode: {mongo_mode})")
except Exception as e:
    logger.error(f"❌ MongoDB Error: {e}")
    sys.exit(1)

# ======================= DATABASE FUNCTIONS =======================
async def ping_mongo():
    global mongo_client, db, col_sessions, col_history, col_admins, col_users, col_accounts_2fa
    try:
        await mongo_client.admin.command('ping')
        return True
    except Exception as e:
        logger.warning(f"⚠️ MongoDB ping failed ({e}), retrying with direct URI...")
        try:
            mongo_client = AsyncIOMotorClient(
                MONGO_URI_DIRECT,
                serverSelectionTimeoutMS=10000,
                connectTimeoutMS=15000,
                socketTimeoutMS=15000,
                tls=True,
                tlsAllowInvalidCertificates=True,
            )
            db = mongo_client['tg_manager_bot']
            col_sessions     = db['sessions']
            col_history      = db['history']
            col_admins       = db['admins']
            col_users        = db['users']
            col_accounts_2fa = db['accounts_2fa']
            await mongo_client.admin.command('ping')
            logger.info("✅ MongoDB reconnected via DIRECT URI")
            return True
        except Exception as e2:
            logger.error(f"❌ MongoDB direct also failed: {e2}")
            return False

async def load_db_admins():
    global db_admin_list
    try:
        cursor = col_admins.find({})
        db_admin_list = []
        async for doc in cursor:
            db_admin_list.append(int(doc['user_id']))
        logger.info(f"👮 Loaded {len(db_admin_list)} admins")
    except Exception as e:
        logger.error(f"Error loading admins: {e}")

async def add_admin_db(user_id):
    try:
        await col_admins.update_one(
            {'user_id': int(user_id)},
            {'$set': {'user_id': int(user_id), 'added_at': datetime.datetime.utcnow()}},
            upsert=True
        )
        await load_db_admins()
        return True
    except Exception as e:
        logger.error(f"Add admin error: {e}")
        return False

async def remove_admin_db(user_id):
    try:
        await col_admins.delete_one({'user_id': int(user_id)})
        await load_db_admins()
        return True
    except Exception as e:
        logger.error(f"Remove admin error: {e}")
        return False

async def load_db_users():
    global db_user_list
    try:
        cursor = col_users.find({})
        db_user_list = []
        async for doc in cursor:
            db_user_list.append(int(doc['user_id']))
        logger.info(f"👥 Loaded {len(db_user_list)} users")
    except Exception as e:
        logger.error(f"Error loading users: {e}")

async def add_user_db(user_id):
    try:
        await col_users.update_one(
            {'user_id': int(user_id)},
            {'$set': {'user_id': int(user_id), 'added_at': datetime.datetime.utcnow()}},
            upsert=True
        )
        await load_db_users()
        return True
    except Exception as e:
        logger.error(f"Add user error: {e}")
        return False

async def remove_user_db(user_id):
    try:
        await col_users.delete_one({'user_id': int(user_id)})
        await load_db_users()
        return True
    except Exception as e:
        logger.error(f"Remove user error: {e}")
        return False

def is_super_admin(user_id):
    return user_id in SUPER_ADMIN_IDS

def is_bot_admin(user_id):
    return (user_id in SUPER_ADMIN_IDS) or (user_id in db_admin_list)

def is_authorized_user(user_id):
    return is_bot_admin(user_id) or (user_id in db_user_list)

def get_user_role(user_id):
    if user_id in SUPER_ADMIN_IDS:
        return "⭐ SUPER ADMIN"
    elif user_id in db_admin_list:
        return "🔧 ADMIN"
    elif user_id in db_user_list:
        return "👤 USER"
    else:
        return "❌ UNAUTHORIZED"

async def get_all_sessions_db():
    try:
        cursor = col_sessions.find({})
        sessions = {}
        async for doc in cursor:
            sessions[doc['phone']] = doc['session']
        return sessions
    except Exception as e:
        logger.error(f"Fetch sessions error: {e}")
        return {}

async def get_session_by_phone(phone):
    try:
        doc = await col_sessions.find_one({'phone': phone})
        return doc['session'] if doc else None
    except Exception as e:
        logger.error(f"Fetch session error: {e}")
        return None

async def add_session_db(phone, session_str):
    await col_sessions.update_one(
        {'phone': phone},
        {'$set': {'phone': phone, 'session': session_str, 'updated_at': datetime.datetime.utcnow()}},
        upsert=True
    )
    global accounts_cache, accounts_cache_time
    accounts_cache = []
    accounts_cache_time = 0

async def delete_session_db(phone):
    await col_sessions.delete_one({'phone': phone})
    global accounts_cache, accounts_cache_time, twofa_cache, devices_cache, otp_cache
    accounts_cache = []
    accounts_cache_time = 0
    twofa_cache.pop(phone, None)
    devices_cache.pop(phone, None)
    otp_cache.pop(phone, None)

async def log_activity_db(phone, action, target, status):
    try:
        await col_history.insert_one({
            'phone': phone,
            'action': action,
            'target': target,
            'status': status,
            'timestamp': datetime.datetime.utcnow()
        })
    except Exception as e:
        logger.error(f"Log error: {e}")

async def get_recent_history_db(limit=10):
    try:
        cursor = col_history.find({}).sort('timestamp', -1).limit(limit)
        logs = []
        async for doc in cursor:
            time_str = doc['timestamp'].strftime('%H:%M:%S')
            icon = "✅" if "Joined" in doc['status'] else "❌" if "Error" in doc['status'] else "⚠️"
            logs.append(f"[{time_str}] {icon} {doc['phone']} → {doc['status']}")
        return logs
    except Exception:
        return []

# ======================= FAST CACHED FUNCTIONS =======================
async def get_cached_accounts():
    global accounts_cache, accounts_cache_time
    current_time = time.time()
    if accounts_cache and (current_time - accounts_cache_time) < 30:
        return accounts_cache
    accounts_cache = []
    for phone in active_clients.keys():
        if phone in twofa_cache:
            has_2fa = twofa_cache[phone]
        else:
            twofa_doc = await col_accounts_2fa.find_one({'phone': phone})
            has_2fa = bool(twofa_doc and twofa_doc.get('twofa_password'))
            twofa_cache[phone] = has_2fa
        accounts_cache.append({"phone": phone, "has_2fa": has_2fa})
    accounts_cache_time = current_time
    return accounts_cache

async def get_cached_2fa(phone: str):
    if phone in twofa_cache:
        return twofa_cache[phone]
    twofa_doc = await col_accounts_2fa.find_one({'phone': phone})
    has_2fa = bool(twofa_doc and twofa_doc.get('twofa_password'))
    twofa_cache[phone] = has_2fa
    return has_2fa

async def get_cached_twofa_password(phone: str):
    twofa_doc = await col_accounts_2fa.find_one({'phone': phone})
    return twofa_doc.get('twofa_password') if twofa_doc else None

# ======================= FAST DEVICE MANAGEMENT =======================
async def get_devices_fast(phone: str, force: bool = False):
    global devices_cache
    if not force and phone in devices_cache:
        cache_time, sessions = devices_cache[phone]
        if time.time() - cache_time < 60:
            return sessions, None
    if phone not in active_clients:
        return None, "Account not active"
    try:
        sessions = await active_clients[phone](functions.account.GetAuthorizationsRequest())
        devices_cache[phone] = (time.time(), sessions)
        return sessions, None
    except Exception as e:
        return None, str(e)

# ======================= OTP FUNCTIONS =======================
async def otp_searcher(session_string: str, api_id: int, api_hash: str, twofa_password: Optional[str] = None) -> Optional[str]:
    client = None
    try:
        client = TelegramClient(StringSession(session_string), api_id, api_hash)
        await client.connect()
        if not await client.is_user_authorized():
            return None
        latest_otp = None
        otp_time = None
        try:
            async for msg in client.iter_messages("Telegram", limit=50):
                if msg.text:
                    text_lower = msg.text.lower()
                    if any(k in text_lower for k in OTP_KEYWORDS):
                        matches = re.findall(r'\b\d{5,6}\b', msg.text)
                        for match in matches:
                            if msg.date:
                                ct = msg.date.timestamp()
                                if latest_otp is None or ct > otp_time:
                                    otp_time = ct
                                    latest_otp = match
                                break
            if not latest_otp:
                try:
                    async for msg in client.iter_messages(777000, limit=50):
                        if msg.text:
                            text_lower = msg.text.lower()
                            if any(k in text_lower for k in OTP_KEYWORDS):
                                matches = re.findall(r'\b\d{5,6}\b', msg.text)
                                for match in matches:
                                    if msg.date:
                                        ct = msg.date.timestamp()
                                        if latest_otp is None or ct > otp_time:
                                            otp_time = ct
                                            latest_otp = match
                                        break
                except Exception:
                    pass
        except Exception as e:
            logger.error(f"OTP search error: {e}")
        return latest_otp
    except Exception as e:
        logger.error(f"OTP error: {e}")
        return None
    finally:
        if client:
            try:
                await client.disconnect()
            except:
                pass

async def get_latest_otp_async(session_string: str, api_id: int, api_hash: str, twofa_password: Optional[str] = None) -> Optional[str]:
    try:
        return await otp_searcher(session_string, api_id, api_hash, twofa_password)
    except Exception as e:
        logger.error(f"Get OTP error: {e}")
        return None

# ======================= HELPER FUNCTIONS =======================
def parse_join_target(link: str):
    link = link.strip()
    username_match = re.search(r"(?:t\.me/|@)([a-zA-Z0-9_]{5,32})", link)
    if username_match and "joinchat" not in link and "+" not in link:
        return ("public", username_match.group(1))
    invite_match = re.search(r"t\.me/(?:\+|joinchat/)([a-zA-Z0-9_-]+)", link)
    if invite_match:
        return ("private", invite_match.group(1))
    return (None, None)

def parse_vc_link(link: str):
    link = link.strip().replace(" ", "")
    for prefix in ["https://", "http://", "www.", "t.me/", "telegram.me/"]:
        link = link.replace(prefix, "")
    if "?" in link:
        link = link.split("?")[0]
    is_private = False
    identifier = link
    if "joinchat/" in link:
        is_private = True
        identifier = link.split("joinchat/")[1].replace("/", "")
    elif link.startswith("+"):
        is_private = True
        identifier = link[1:].replace("/", "")
    else:
        is_private = False
        identifier = link.replace("@", "").replace("/", "")
    return is_private, identifier

async def start_saved_clients():
    sessions = await get_all_sessions_db()
    logger.info(f"🔄 Loading {len(sessions)} sessions...")
    count = 0
    for phone, session_str in sessions.items():
        try:
            client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
            await client.connect()
            if await client.is_user_authorized():
                active_clients[phone] = client
                count += 1
                asyncio.create_task(keep_alive(client))
            else:
                logger.warning(f"⚠️ Session expired: {phone}")
        except Exception as e:
            logger.error(f"❌ Failed to connect {phone}: {e}")
    logger.info(f"✅ Connected {count} accounts")
    await get_cached_accounts()

async def keep_alive(client):
    while not SHUTDOWN:
        try:
            await client.get_me()
            await asyncio.sleep(600)
        except Exception:
            break

# ======================= PERSISTENT VC MONITOR =======================
async def monitor_vc(client, entity, phone, identifier):
    while phone in VC_MONITORS and not SHUTDOWN:
        try:
            full_chat = await client(GetFullChannelRequest(entity))
            call_obj = full_chat.full_chat.call
            if not call_obj:
                logger.info(f"[{phone}] VC ended, stopping monitor")
                if phone in VC_MONITORS:
                    del VC_MONITORS[phone]
                break
            try:
                my_ssrc = random.randint(10000, 99999999)
                params = DataJSON(data=json.dumps({"min_version": 2, "ssrc": my_ssrc, "muted": True}))
                await client(JoinGroupCallRequest(call=call_obj, join_as=await client.get_input_entity('me'), params=params, muted=True))
            except UserAlreadyParticipantError:
                pass
            except Exception as e:
                logger.error(f"[{phone}] VC monitor join error: {e}")
        except Exception as e:
            logger.error(f"[{phone}] VC monitor error: {e}")
        await asyncio.sleep(15)

async def _worker_vc_join_persistent(client, phone, identifier, is_private):
    try:
        entity = None
        if is_private:
            try:
                updates = await client(ImportChatInviteRequest(identifier))
                if updates.chats:
                    entity = updates.chats[0]
            except UserAlreadyParticipantError:
                try:
                    invite_info = await client(CheckChatInviteRequest(identifier))
                    if hasattr(invite_info, 'chat'):
                        entity = invite_info.chat
                    elif hasattr(invite_info, 'title'):
                        target_title = invite_info.title
                        async for dialog in client.iter_dialogs(limit=None):
                            if dialog.title == target_title:
                                entity = dialog.entity
                                break
                except Exception as e:
                    return 0, f"Already in but resolve failed: {str(e)[:50]}"
            except InviteRequestSentError:
                return 0, "Join request sent to admin (pending approval)"
            except FloodWaitError as e:
                return 0, f"Flood wait {e.seconds}s on channel join"
            except Exception as e:
                return 0, f"Failed to join private channel: {str(e)[:50]}"
        else:
            try:
                await client(JoinChannelRequest(identifier))
            except UserAlreadyParticipantError:
                pass
            except Exception as e:
                return 0, f"Failed to join public channel: {str(e)[:50]}"
            try:
                entity = await client.get_entity(identifier)
            except Exception as e:
                return 0, f"Failed to resolve public entity: {str(e)[:50]}"
        if not entity:
            return 0, "Could not obtain channel/group entity"
        full_chat = await client(GetFullChannelRequest(entity))
        if not full_chat.full_chat.call:
            return 0, "No active voice chat in this channel"
        call_obj = full_chat.full_chat.call
        my_ssrc = random.randint(10000, 99999999)
        params = DataJSON(data=json.dumps({"min_version": 2, "ssrc": my_ssrc, "muted": True}))
        await client(JoinGroupCallRequest(call=call_obj, join_as=await client.get_input_entity('me'), params=params, muted=True))
        if phone in VC_MONITORS:
            VC_MONITORS[phone].cancel()
        VC_MONITORS[phone] = asyncio.create_task(monitor_vc(client, entity, phone, identifier))
        return 1, "Joined VC with persistent monitor"
    except Exception as e:
        return 0, f"Error: {str(e)[:50]}"

async def process_voice_join_persistent_all(raw_link):
    is_private, identifier = parse_vc_link(raw_link)
    if not identifier:
        return to_fancy_style("❌ Invalid voice chat link")
    all_phones = list(active_clients.keys())
    tasks = []
    for phone in all_phones:
        client = active_clients[phone]
        await asyncio.sleep(random.uniform(0.05, 0.2))
        tasks.append(_worker_vc_join_persistent(client, phone, identifier, is_private))
    results = await asyncio.gather(*tasks)
    success_list = []
    fail_list = []
    for phone, (status, reason) in zip(all_phones, results):
        if status == 1:
            success_list.append((phone, reason))
        else:
            fail_list.append((phone, reason))
    total = len(all_phones)
    success_count = len(success_list)
    fail_count = len(fail_list)
    report = f"✅ VC JOIN (PERSISTENT) COMPLETED\n─────────────────────────────────────\n📊 Total: {total} | ✅ Joined: {success_count} | ❌ Failed: {fail_count}\n"
    if fail_list:
        report += f"\n❌ FAILED ACCOUNTS:\n"
        for phone, reason in fail_list[:15]:
            report += f"  └ {phone} → {reason}\n"
        if len(fail_list) > 15:
            report += f"  └ ... and {len(fail_list)-15} more\n"
    if success_list:
        report += f"\n✅ SUCCESSFUL ACCOUNTS:\n"
        for phone, reason in success_list[:10]:
            report += f"  └ {phone}\n"
        if len(success_list) > 10:
            report += f"  └ ... and {len(success_list)-10} more\n"
    return to_fancy_style(report)

async def leave_all_voice_chats():
    for phone, task in list(VC_MONITORS.items()):
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        del VC_MONITORS[phone]
    leave_tasks = []
    for phone, client in active_clients.items():
        async def leave_one(client, phone):
            try:
                dialogs = await client.get_dialogs(limit=30)
                for dialog in dialogs:
                    try:
                        entity = dialog.entity
                        full_chat = await client(GetFullChannelRequest(entity))
                        if full_chat.full_chat.call:
                            await client(LeaveGroupCallRequest(full_chat.full_chat.call))
                            logger.info(f"[{phone}] Left VC in {dialog.title}")
                    except:
                        pass
            except:
                pass
        leave_tasks.append(leave_one(client, phone))
    await asyncio.gather(*leave_tasks)
    return to_fancy_style("✅ Finished leaving all voice chats and stopped monitors.")

# ======================= NAVIGATION FUNCTIONS =======================
async def get_next_account(current_phone: str) -> Optional[str]:
    accounts = await get_cached_accounts()
    for i, acc in enumerate(accounts):
        if acc['phone'] == current_phone:
            if i + 1 < len(accounts):
                return accounts[i + 1]['phone']
    return None

async def get_previous_account(current_phone: str) -> Optional[str]:
    accounts = await get_cached_accounts()
    for i, acc in enumerate(accounts):
        if acc['phone'] == current_phone:
            if i - 1 >= 0:
                return accounts[i - 1]['phone']
    return None

async def get_account_position(current_phone: str) -> tuple:
    accounts = await get_cached_accounts()
    for i, acc in enumerate(accounts):
        if acc['phone'] == current_phone:
            return i + 1, len(accounts)
    return 1, len(accounts)

# ======================= UI MESSAGES =======================
def get_main_menu(user_id):
    role = get_user_role(user_id)
    raw = (
        f"🔥 **𝖱ᴏᴄᴋʏ 𝖯ᴀᴘᴀ 𝖬2ᴍ** 🔥\n"
        f"─────────────────────────────────────\n"
        f"📲 **Status:** `Turbo ⚡`\n"
        f"🛡️ **Immune IDs:** `Active` ✅\n"
        f"👤 **Role:** {role}\n"
    )
    return to_fancy_style(raw)

def get_accounts_list_ui(accounts: List[Dict], page: int = 0) -> Tuple[str, List[List]]:
    if not accounts:
        raw = f"📋 ACCOUNTS\n─────────────────────────────────────\n❌ No accounts found\n"
        return to_fancy_style(raw), [[fancy_button("➕ ADD", b"menu_add_acc"), fancy_button("◀️ BACK", b"cancel")]]
    start_idx = page * ACCOUNTS_PER_PAGE
    end_idx = min(start_idx + ACCOUNTS_PER_PAGE, len(accounts))
    total_pages = (len(accounts) + ACCOUNTS_PER_PAGE - 1) // ACCOUNTS_PER_PAGE
    lines = [
        f"📋 ACCOUNT LIST",
        f"─────────────────────────────────────",
        f"📊 Total: {len(accounts)} | Page {page+1}/{total_pages}",
        f"─────────────────────────────────────"
    ]
    for acc in accounts[start_idx:end_idx]:
        phone = acc.get('phone', 'Unknown')
        has_2fa = acc.get('has_2fa', False)
        twofa_icon = "🔐" if has_2fa else "📱"
        lines.append(f"{twofa_icon} {phone}")
    lines.append(f"─────────────────────────────────────")
    raw = "\n".join(lines)
    message = to_fancy_style(raw)
    buttons = []
    for acc in accounts[start_idx:end_idx]:
        phone = acc.get('phone', 'Unknown')
        display_phone = phone if len(phone) <= 15 else phone[:12] + "..."
        buttons.append([fancy_button(f"📱 {display_phone}", f"acc_{phone}".encode())])
    nav_buttons = []
    if page > 0:
        nav_buttons.append(fancy_button("◀ PREV", f"acc_page_{page - 1}".encode()))
    if page < total_pages - 1:
        nav_buttons.append(fancy_button("NEXT ▶", f"acc_page_{page + 1}".encode()))
    if nav_buttons:
        buttons.append(nav_buttons)
    buttons.append([fancy_button("➕ ADD", b"menu_add_acc"), fancy_button("◀️ BACK", b"cancel")])
    return message, buttons

def get_account_detail_ui(phone: str, has_2fa: bool = False, current_pos: int = 1, total: int = 1, prev_phone: str = None, next_phone: str = None) -> Tuple[str, List[List]]:
    twofa_status = "✅ Saved" if has_2fa else "❌ Not saved"
    raw = (
        f"📱 ACCOUNT DETAILS\n"
        f"─────────────────────────────────────\n"
        f"📞 Phone: {phone}\n"
        f"🟢 Status: Active\n"
        f"🔐 2FA: {twofa_status}\n"
        f"─────────────────────────────────────\n"
        f"📌 Account: {current_pos}/{total}\n"
    )
    message = to_fancy_style(raw)
    nav_row = []
    if prev_phone:
        nav_row.append(fancy_button("◀️ PREV", f"nav_acc_{prev_phone}".encode()))
    if next_phone:
        nav_row.append(fancy_button("NEXT ▶️", f"nav_acc_{next_phone}".encode()))
    buttons = []
    if nav_row:
        buttons.append(nav_row)
    buttons.append([fancy_button("🔑 GET OTP", f"get_otp_{phone}".encode())])
    buttons.append([fancy_button("📱 DEVICES", f"devices_{phone}".encode())])
    buttons.append([fancy_button("🗑 DELETE", f"delete_acc_{phone}".encode())])
    buttons.append([fancy_button("◀️ BACK TO LIST", b"back_to_accounts")])
    return message, buttons

def get_devices_list_ui(phone: str, sessions_data, current_pos: int = 1, total: int = 1) -> Tuple[str, List[List]]:
    raw = (
        f"📱 DEVICES - {phone}\n"
        f"─────────────────────────────────────\n"
    )
    device_count = 0
    if sessions_data and hasattr(sessions_data, 'authorizations'):
        for auth in sessions_data.authorizations:
            device_count += 1
            is_current = getattr(auth, 'current', False)
            app_name = getattr(auth, 'app_name', 'Unknown')
            device_model = getattr(auth, 'device_model', 'Unknown')
            platform = getattr(auth, 'platform', 'Unknown')
            country = getattr(auth, 'country', 'Unknown')
            if is_current:
                raw += f"\n🔸 DEVICE #{device_count} 🤖 BOT (CURRENT)\n"
            else:
                raw += f"\n🔹 DEVICE #{device_count}\n"
            raw += f"   📱 {app_name}\n"
            raw += f"   💻 {device_model}\n"
            raw += f"   🔧 {platform}\n"
            raw += f"   🌍 {country}\n"
    if device_count == 0:
        raw += f"\n❌ No devices found"
    raw += f"\n─────────────────────────────────────\n📌 {current_pos}/{total}"
    message = to_fancy_style(raw)
    buttons = []
    if sessions_data and hasattr(sessions_data, 'authorizations'):
        for auth in sessions_data.authorizations:
            if not getattr(auth, 'current', False):
                hash_id = getattr(auth, 'hash', 0)
                buttons.append([fancy_button(f"🗑 TERMINATE DEVICE #{device_count}", f"terminate_dev_{phone}_{hash_id}".encode())])
    buttons.append([fancy_button("🔄 REFRESH", f"refresh_devices_{phone}".encode())])
    buttons.append([fancy_button("◀️ BACK", f"acc_{phone}".encode())])
    return message, buttons

def get_otp_result_ui(phone: str, otp: Optional[str], twofa: Optional[str] = None, error: Optional[str] = None, current_pos: int = 1, total: int = 1, prev_phone: str = None, next_phone: str = None) -> Tuple[str, List[List]]:
    if error:
        raw = (
            f"🔐 OTP RESULT\n"
            f"─────────────────────────────────────\n"
            f"📞 Phone: {phone}\n"
            f"❌ Status: Failed\n"
            f"⚠️ Error: {error}\n"
            f"─────────────────────────────────────\n"
            f"📌 Account: {current_pos}/{total}\n"
        )
    elif otp:
        raw = (
            f"🔐 OTP RESULT\n"
            f"─────────────────────────────────────\n"
            f"📞 Phone: {phone}\n"
            f"✅ Status: Success\n"
            f"🔑 OTP: {otp}\n"
        )
        if twofa and twofa != 'Not Set':
            raw += f"🔐 2FA: {twofa}\n"
        raw += (
            f"─────────────────────────────────────\n"
            f"📌 Account: {current_pos}/{total}\n"
        )
    else:
        raw = (
            f"🔐 OTP RESULT\n"
            f"─────────────────────────────────────\n"
            f"📞 Phone: {phone}\n"
            f"⚠️ Status: No OTP Found\n"
            f"─────────────────────────────────────\n"
            f"📌 Account: {current_pos}/{total}\n"
        )
    message = to_fancy_style(raw)
    nav_row = []
    if prev_phone:
        nav_row.append(fancy_button("◀️ PREV", f"nav_acc_{prev_phone}".encode()))
    if next_phone:
        nav_row.append(fancy_button("NEXT ▶️", f"nav_acc_{next_phone}".encode()))
    buttons = []
    if nav_row:
        buttons.append(nav_row)
    buttons.append([fancy_button("🔄 RETRY", f"refresh_otp_{phone}".encode())])
    buttons.append([fancy_button("◀️ BACK TO ACCOUNT", f"acc_{phone}".encode())])
    buttons.append([fancy_button("◀️ BACK TO LIST", b"back_to_accounts")])
    return message, buttons

# ======================= BUTTONS =======================
def get_main_btns(user_id):
    is_super = is_super_admin(user_id)
    is_admin = is_bot_admin(user_id)
    buttons = [
        [fancy_button("👤 ᴀᴅᴅ ɪᴅ", b"login")],
        [fancy_button("🚀 ʀᴏᴛᴀᴛɪᴏɴ ᴊᴏɪɴ", b"rotation_join_menu"), fancy_button("🔫 ʟᴇᴀᴠᴇ ᴀʟʟ", b"leave_all")],
        [Button.url(to_fancy_style("👨‍💻 𝐒ᴀɢᴀʀ 𝐁ʜᴀɪ"), "https://t.me/SAGAR_8000")]
    ]
    if is_admin:
        admin_row = [fancy_button("➕ ᴀᴅᴅ ᴀᴅᴍɪɴ/ᴜꜱᴇʀ", b"add_admin_user")]
        if is_super:
            admin_row.append(fancy_button("📋 ᴀᴅᴍɪɴ ʟɪꜱᴛ", b"view_adms"))
            buttons.insert(1, [fancy_button("📑 ɪᴅ ʟɪꜱᴛ", b"list")])
        buttons.insert(1, admin_row)
    return buttons

def get_add_admin_user_menu():
    return [
        [fancy_button("➕ ᴀᴅᴅ ᴀᴅᴍɪɴ", b"add_admin_start")],
        [fancy_button("➕ ᴀᴅᴅ ᴜꜱᴇʀ", b"add_user_start")],
        [fancy_button("◀️ ʙᴀᴄᴋ", b"cancel")]
    ]

def get_rotation_join_menu_buttons():
    return [
        [fancy_button("📢 𝐍𝐨𝐫𝐦𝐚𝐥 𝐉𝐨𝐢𝐧", b"vc_join")],
        [fancy_button("🎤 𝐕𝐨𝐢𝐜𝐞 𝐂𝐡𝐚𝐭 𝐉𝐨𝐢𝐧 (𝐏𝐞𝐫𝐬𝐢𝐬𝐭𝐞𝐧𝐭)", b"vc_join_persistent")],
        [fancy_button("🚪 𝐋𝐞𝐚𝐯𝐞 𝐀𝐥𝐥 𝐕𝐂", b"vc_leave_all")],
        [fancy_button("◀️ 𝐁𝐚𝐜𝐤", b"cancel")]
    ]

def get_cancel_button():
    return [[fancy_button("❌ CANCEL", b"cancel")]]

def get_back_button():
    return [[fancy_button("◀️ BACK", b"cancel")]]

def get_quantity_buttons():
    return [
        [fancy_button("🔟 10", b"qty_10"), fancy_button("🖐️ 50", b"qty_50")],
        [fancy_button("💯 100", b"qty_100"), fancy_button("♾️ ALL", b"qty_all")],
        [fancy_button("🔢 CUSTOM", b"qty_custom")],
        [fancy_button("❌ CANCEL", b"cancel")]
    ]

def get_confirm_buttons():
    return [
        [fancy_button("✅ YES", b"exec_leave_all")],
        [fancy_button("❌ NO", b"cancel")]
    ]

# ======================= LOGIC EXECUTORS =======================
async def execute_join_task(event, task_data, count_limit):
    link_type = task_data['link_type']
    target = task_data['target']
    delay = task_data['delay']
    display_link = task_data['display_link']
    all_phones = list(active_clients.keys())
    selected_phones = all_phones[:count_limit]
    raw = (
        f"🚀 JOIN TASK INITIATED\n"
        f"─────────────────────────────────────\n"
        f"🎯 Target: {display_link}\n"
        f"👥 Accounts: {len(selected_phones)}\n"
        f"⏱️ Delay: {delay}s\n"
    )
    status_msg = await event.respond(to_fancy_style(raw))
    success = 0
    failed = 0
    for i, phone in enumerate(selected_phones):
        client = active_clients[phone]
        status_log = "Unknown"
        try:
            if link_type == 'public':
                await client(JoinChannelRequest(target))
                status_log = "✅ Joined"
            else:
                await client(ImportChatInviteRequest(target))
                status_log = "✅ Joined"
            success += 1
        except UserAlreadyParticipantError:
            status_log = "⚠️ Already joined"
            success += 1
        except InviteRequestSentError:
            status_log = "📨 Request sent"
            success += 1
        except FloodWaitError as e:
            status_log = f"⏱️ Flood wait {e.seconds}s"
            failed += 1
        except Exception as e:
            status_log = f"❌ {str(e)[:30]}"
            failed += 1
        await log_activity_db(phone, "JOIN", display_link, status_log)
        if (i + 1) % 5 == 0 or (i + 1) == len(selected_phones):
            pct = int((i+1)/len(selected_phones)*100)
            bar = "█" * (pct//5) + "░" * (20 - pct//5)
            raw_progress = (
                f"🔄 PROCESSING TASK\n"
                f"─────────────────────────────────────\n"
                f"[{bar}] {pct}%\n"
                f"─────────────────────────────────────\n"
                f"✅ Success: {success}\n"
                f"❌ Failed: {failed}\n"
            )
            await status_msg.edit(to_fancy_style(raw_progress))
        await asyncio.sleep(delay)
    raw_complete = (
        f"✅ TASK COMPLETED!\n"
        f"─────────────────────────────────────\n"
        f"🎯 Target: {display_link}\n"
        f"✅ Success: {success}\n"
        f"❌ Failed: {failed}\n"
    )
    await status_msg.edit(to_fancy_style(raw_complete), buttons=get_main_btns(event.sender_id))

async def execute_leave_specific(event, link, delay=2):
    link_type, target = parse_join_target(link)
    if not link_type:
        return await event.respond(to_fancy_style("❌ Invalid link format!"))
    status_msg = await event.respond(to_fancy_style(f"📤 Leaving channel: {link}"))
    left_count = 0
    for phone, client in active_clients.items():
        try:
            if link_type == 'public':
                await client(LeaveChannelRequest(target))
            else:
                entity = await client.get_entity(link)
                await client.delete_dialog(entity)
            left_count += 1
        except Exception as e:
            logger.error(f"Leave error {phone}: {e}")
        await asyncio.sleep(delay)
    await status_msg.edit(to_fancy_style(f"✅ Done! Left from {left_count} accounts"), buttons=get_main_btns(event.sender_id))

async def execute_leave_all_channels(event):
    status_msg = await event.respond(to_fancy_style("⚠️ MASS LEAVE INITIATED..."))
    total_left = 0
    for phone, client in active_clients.items():
        try:
            async for dialog in client.iter_dialogs():
                if dialog.is_channel or dialog.is_group:
                    try:
                        await client.delete_dialog(dialog.entity)
                        total_left += 1
                        await asyncio.sleep(0.5)
                    except Exception:
                        pass
        except Exception as e:
            logger.error(f"Error on {phone}: {e}")
    await status_msg.edit(to_fancy_style(f"✅ Mass leave completed!\nRemoved from {total_left} chats"), buttons=get_main_btns(event.sender_id))

# ==================== FAST OTP FETCH =======================
async def fetch_and_show_otp_fast(event, phone: str):
    global otp_cache
    if phone in otp_cache:
        cached_otp, cached_time = otp_cache[phone]
        if time.time() - cached_time < 60:
            pos, total = await get_account_position(phone)
            prev_phone = await get_previous_account(phone)
            next_phone = await get_next_account(phone)
            twofa_password = await get_cached_twofa_password(phone)
            message, buttons = get_otp_result_ui(phone, cached_otp, twofa_password, None, pos, total, prev_phone, next_phone)
            await event.edit(message, buttons=buttons)
            return
    session_str = await get_session_by_phone(phone)
    if not session_str:
        pos, total = await get_account_position(phone)
        prev_phone = await get_previous_account(phone)
        next_phone = await get_next_account(phone)
        message, buttons = get_otp_result_ui(phone, None, None, "Session not found", pos, total, prev_phone, next_phone)
        await event.edit(message, buttons=buttons)
        return
    twofa_password = await get_cached_twofa_password(phone)
    otp = await get_latest_otp_async(session_str, API_ID, API_HASH, twofa_password)
    if otp:
        otp_cache[phone] = (otp, time.time())
    pos, total = await get_account_position(phone)
    prev_phone = await get_previous_account(phone)
    next_phone = await get_next_account(phone)
    if otp:
        message, buttons = get_otp_result_ui(phone, otp, twofa_password, None, pos, total, prev_phone, next_phone)
    else:
        message, buttons = get_otp_result_ui(phone, None, twofa_password, "No OTP found. Make sure a code was sent recently.", pos, total, prev_phone, next_phone)
    await event.edit(message, buttons=buttons)

# ======================= BOT INIT =======================
if os.path.exists('bot_session.session'):
    try:
        os.remove('bot_session.session')
    except:
        pass

bot = TelegramClient('bot_session', API_ID, API_HASH)

# ======================= HANDLERS =======================
@bot.on(events.NewMessage(pattern='/start'))
async def start_handler(event):
    if not await check_bot_expiration():
        return await event.respond(to_fancy_style(
            f"❌ LICENSE EXPIRED!\n─────────────────────────────────────\nContact developer to renew.\n"
        ))
    if not is_authorized_user(event.sender_id):
        return await event.respond(to_fancy_style(
            f"❌ ACCESS DENIED\n─────────────────────────────────────\nYou are not authorized.\nContact bot owner for access.\n"
        ))
    menu = get_main_btns(event.sender_id)
    caption = get_main_menu(event.sender_id)
    if WELCOME_IMAGE:
        try:
            await bot.send_file(event.chat_id, WELCOME_IMAGE, caption=caption, buttons=menu)
        except Exception:
            await event.respond(caption, buttons=menu)
    else:
        await event.respond(caption, buttons=menu)

@bot.on(events.CallbackQuery)
async def callback_handler(event):
    if not await check_bot_expiration():
        return await event.answer("❌ Bot license expired! Contact developer.", alert=True)
    if not is_authorized_user(event.sender_id):
        return await event.answer("❌ Access Denied!", alert=True)
    data = event.data.decode('utf-8')
    chat_id = event.chat_id
    user_id = event.sender_id
    is_super = is_super_admin(user_id)

    if data == "cancel":
        if chat_id in task_states:
            del task_states[chat_id]
        if chat_id in account_pagination:
            del account_pagination[chat_id]
        await event.edit(get_main_menu(user_id), buttons=get_main_btns(user_id))

    elif data == "add_admin_user":
        if not is_super:
            return await event.answer(to_fancy_style("🔒 Only Super Admin can add admins or users!"), alert=True)
        await event.edit(to_fancy_style(
            f"➕ 𝐀𝐃𝐃 𝐀𝐃𝐌𝐈𝐍 / 𝐔𝐒𝐄𝐑\n─────────────────────────────────────\nChoose what to add:\n"
        ), buttons=get_add_admin_user_menu())

    elif data == "add_admin_start":
        if not is_super:
            return await event.answer(to_fancy_style("🔒 Only Super Admin can add admins!"), alert=True)
        task_states[chat_id] = {'type': 'add_admin', 'step': 'ask_id'}
        await event.edit(to_fancy_style(
            f"➕ 𝐀𝐃𝐃 𝐀𝐃𝐌𝐈𝐍\n─────────────────────────────────────\nSend Telegram User ID\n"
        ), buttons=get_cancel_button())

    elif data == "add_user_start":
        if not is_super:
            return await event.answer(to_fancy_style("🔒 Only Super Admin can add users!"), alert=True)
        task_states[chat_id] = {'type': 'add_user', 'step': 'ask_id'}
        await event.edit(to_fancy_style(
            f"➕ 𝐀𝐃𝐃 𝐔𝐒𝐄𝐑\n─────────────────────────────────────\nSend Telegram User ID\n"
        ), buttons=get_cancel_button())

    elif data == "view_adms":
        if not is_super:
            return await event.answer(to_fancy_style("🔒 Only Super Admin!"), alert=True)
        if not db_admin_list:
            return await event.answer(to_fancy_style("No DB admins!"), alert=True)
        msg = "📋 **Admin List:**\n" + "\n".join([f"• `{uid}`" for uid in db_admin_list])
        await event.edit(to_fancy_style(msg), buttons=[[fancy_button("◀️ BACK", b"cancel")]])

    elif data == "list":
        if not is_super:
            return await event.answer(to_fancy_style("🔒 Only Super Admin!"), alert=True)
        account_pagination[chat_id] = 0
        accounts_list = await get_cached_accounts()
        if not accounts_list:
            await event.edit(
                to_fancy_style(f"📋 ACCOUNTS\n─────────────────────────────────────\n❌ No accounts found\n"),
                buttons=[[fancy_button("➕ ADD", b"menu_add_acc"), fancy_button("◀️ BACK", b"cancel")]]
            )
            return
        page = account_pagination.get(chat_id, 0)
        message, buttons = get_accounts_list_ui(accounts_list, page)
        await event.edit(message, buttons=buttons)

    elif data == "rotation_join_menu":
        await event.edit(to_fancy_style(
            f"🚀 𝐑𝐎𝐓𝐀𝐓𝐈𝐎𝐍 𝐉𝐎𝐈𝐍\n─────────────────────────────────────\nChoose action:\n"
        ), buttons=get_rotation_join_menu_buttons())

    elif data == "vc_join":
        if not active_clients:
            return await event.answer(to_fancy_style("❌ No accounts loaded!"), alert=True)
        task_states[chat_id] = {'type': 'join', 'step': 'ask_link'}
        await event.edit(to_fancy_style(
            f"🔗 𝐍𝐨𝐫𝐦𝐚𝐥 𝐉𝐨𝐢𝐧\n─────────────────────────────────────\nSend channel/group link\n"
        ), buttons=get_cancel_button())

    elif data == "vc_join_persistent":
        if not active_clients:
            return await event.answer(to_fancy_style("❌ No accounts loaded!"), alert=True)
        task_states[chat_id] = {'type': 'vc_persistent', 'step': 'ask_link'}
        await event.edit(to_fancy_style(
            f"🎤 𝐕𝐨𝐢𝐜𝐞 𝐂𝐡𝐚𝐭 𝐉𝐨𝐢𝐧 (𝐏𝐞𝐫𝐬𝐢𝐬𝐭𝐞𝐧𝐭)\n─────────────────────────────────────\nSend voice chat link\nExample: https://t.me/username\n"
        ), buttons=get_cancel_button())

    elif data == "vc_leave_all":
        if not active_clients:
            return await event.answer(to_fancy_style("❌ No accounts loaded!"), alert=True)
        await event.edit(to_fancy_style("🚪 Leaving all voice chats..."), buttons=None)
        result = await leave_all_voice_chats()
        await event.edit(result, buttons=get_main_btns(user_id))

    elif data == "login":
        await event.edit(to_fancy_style(
            f"➕ ADD ACCOUNT\n─────────────────────────────────────\nChoose login method:\n"
        ), buttons=[
            [fancy_button("📱 PHONE", b"add_phone")],
            [fancy_button("🔑 STRING", b"add_string")],
            [fancy_button("◀️ BACK", b"cancel")]
        ])

    elif data == "leave_all":
        if not active_clients:
            return await event.answer(to_fancy_style("No accounts!"), alert=True)
        await event.edit(to_fancy_style(
            f"⚠️ DANGER ZONE\n─────────────────────────────────────\nThis will force ALL accounts to leave ALL channels.\n\nAre you sure?\n"
        ), buttons=get_confirm_buttons())

    elif data == "exec_leave_all":
        await event.edit(to_fancy_style(f"🚀 PROCESSING MASS LEAVE...\n"), buttons=None)
        await execute_leave_all_channels(event)

    elif data.startswith("qty_"):
        if chat_id not in task_states:
            return await event.answer(to_fancy_style("Session expired"), alert=True)
        state = task_states[chat_id]
        if state.get('type') == 'join':
            qty_type = data.split("_")[1]
            if qty_type == "custom":
                state['step'] = 'ask_qty_custom'
                await event.edit(to_fancy_style(
                    f"🔢 CUSTOM AMOUNT\n─────────────────────────────────────\nEnter number of accounts to use\n"
                ), buttons=get_cancel_button())
            else:
                total_accs = len(active_clients)
                if qty_type == "all":
                    count = total_accs
                else:
                    count = int(qty_type)
                if count > total_accs:
                    count = total_accs
                await event.delete()
                await execute_join_task(event, state, count)
                del task_states[chat_id]
        else:
            await event.answer(to_fancy_style("Invalid state"), alert=True)

    elif data == "menu_accounts":
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        account_pagination[chat_id] = 0
        accounts_list = await get_cached_accounts()
        if not accounts_list:
            await event.edit(
                to_fancy_style(f"📋 ACCOUNTS\n─────────────────────────────────────\n❌ No accounts found\n"),
                buttons=[[fancy_button("➕ ADD", b"menu_add_acc"), fancy_button("◀️ BACK", b"cancel")]]
            )
            return
        page = account_pagination.get(chat_id, 0)
        message, buttons = get_accounts_list_ui(accounts_list, page)
        await event.edit(message, buttons=buttons)

    elif data.startswith("acc_page_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        page = int(data.split("_")[2])
        account_pagination[chat_id] = page
        accounts_list = await get_cached_accounts()
        message, buttons = get_accounts_list_ui(accounts_list, page)
        await event.edit(message, buttons=buttons)

    elif data.startswith("acc_") and not data.startswith("acc_page_") and not data.startswith("nav_acc_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("acc_", "")
        if phone in active_clients:
            has_2fa = await get_cached_2fa(phone)
            pos, total = await get_account_position(phone)
            prev_phone = await get_previous_account(phone)
            next_phone = await get_next_account(phone)
            message, buttons = get_account_detail_ui(phone, has_2fa, pos, total, prev_phone, next_phone)
            await event.edit(message, buttons=buttons)
        else:
            await event.answer(to_fancy_style("❌ Account not found"), alert=True)

    elif data.startswith("nav_acc_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("nav_acc_", "")
        if phone in active_clients:
            has_2fa = await get_cached_2fa(phone)
            pos, total = await get_account_position(phone)
            prev_phone = await get_previous_account(phone)
            next_phone = await get_next_account(phone)
            message, buttons = get_account_detail_ui(phone, has_2fa, pos, total, prev_phone, next_phone)
            await event.edit(message, buttons=buttons)
        else:
            await event.answer(to_fancy_style("❌ Account not found"), alert=True)

    elif data.startswith("devices_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("devices_", "")
        if phone not in active_clients:
            return await event.answer(to_fancy_style("❌ Account not active!"), alert=True)
        await event.edit(to_fancy_style(f"📱 {phone}\n🔄 Fetching devices...\n"), buttons=None)
        sessions, error = await get_devices_fast(phone)
        if error:
            pos, total = await get_account_position(phone)
            raw = f"❌ Error: {error}\n─────────────────────────────────────\n📌 {pos}/{total}"
            buttons = [[fancy_button("◀️ BACK", f"acc_{phone}".encode())]]
            await event.edit(to_fancy_style(raw), buttons=buttons)
            return
        pos, total = await get_account_position(phone)
        message, buttons = get_devices_list_ui(phone, sessions, pos, total)
        await event.edit(message, buttons=buttons)

    elif data.startswith("refresh_devices_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("refresh_devices_", "")
        if phone not in active_clients:
            return await event.answer(to_fancy_style("❌ Account not active!"), alert=True)
        if phone in devices_cache:
            del devices_cache[phone]
        await event.edit(to_fancy_style(f"📱 {phone}\n🔄 Refreshing...\n"), buttons=None)
        sessions, error = await get_devices_fast(phone, force=True)
        if error:
            pos, total = await get_account_position(phone)
            raw = f"❌ Error: {error}\n─────────────────────────────────────\n📌 {pos}/{total}"
            buttons = [[fancy_button("◀️ BACK", f"acc_{phone}".encode())]]
            await event.edit(to_fancy_style(raw), buttons=buttons)
            return
        pos, total = await get_account_position(phone)
        message, buttons = get_devices_list_ui(phone, sessions, pos, total)
        await event.edit(message, buttons=buttons)

    elif data.startswith("terminate_dev_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        parts = data.split("_")
        phone = parts[2]
        hash_id = int(parts[3])
        await event.edit(to_fancy_style(f"🗑 Terminating device...\n"), buttons=None)
        if phone not in active_clients:
            return await event.answer(to_fancy_style("❌ Account not active!"), alert=True)
        try:
            await active_clients[phone](functions.account.ResetAuthorizationRequest(hash=hash_id))
            if phone in devices_cache:
                del devices_cache[phone]
            sessions, error = await get_devices_fast(phone, force=True)
            pos, total = await get_account_position(phone)
            if not error:
                message, buttons = get_devices_list_ui(phone, sessions, pos, total)
                await event.edit(message, buttons=buttons)
            else:
                raw = f"✅ Device terminated!\n─────────────────────────────────────\n📌 {pos}/{total}"
                buttons = [[fancy_button("🔄 REFRESH", f"devices_{phone}".encode()), fancy_button("◀️ BACK", f"acc_{phone}".encode())]]
                await event.edit(to_fancy_style(raw), buttons=buttons)
        except Exception as e:
            pos, total = await get_account_position(phone)
            raw = f"❌ Failed: {str(e)}\n─────────────────────────────────────\n📌 {pos}/{total}"
            buttons = [[fancy_button("◀️ BACK", f"acc_{phone}".encode())]]
            await event.edit(to_fancy_style(raw), buttons=buttons)

    elif data.startswith("get_otp_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("get_otp_", "")
        if phone not in active_clients:
            return await event.answer(to_fancy_style("❌ Account not active!"), alert=True)
        await fetch_and_show_otp_fast(event, phone)

    elif data.startswith("refresh_otp_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("refresh_otp_", "")
        if phone not in active_clients:
            return await event.answer(to_fancy_style("❌ Account not active!"), alert=True)
        otp_cache.pop(phone, None)
        await fetch_and_show_otp_fast(event, phone)

    elif data == "back_to_accounts":
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        page = account_pagination.get(chat_id, 0)
        accounts_list = await get_cached_accounts()
        message, buttons = get_accounts_list_ui(accounts_list, page)
        await event.edit(message, buttons=buttons)

    elif data.startswith("delete_acc_"):
        if not is_bot_admin(user_id):
            return await event.answer(to_fancy_style("🔒 Admin access required!"), alert=True)
        phone = data.replace("delete_acc_", "")
        if phone in active_clients:
            if phone in VC_MONITORS:
                VC_MONITORS[phone].cancel()
                del VC_MONITORS[phone]
            await active_clients[phone].disconnect()
            del active_clients[phone]
        await delete_session_db(phone)
        await col_accounts_2fa.delete_one({'phone': phone})
        await event.answer(to_fancy_style("✅ Account deleted!"), alert=True)
        page = account_pagination.get(chat_id, 0)
        accounts_list = await get_cached_accounts()
        message, buttons = get_accounts_list_ui(accounts_list, page)
        await event.edit(message, buttons=buttons)

    elif data == "menu_add_acc":
        await event.edit(to_fancy_style(
            f"➕ ADD ACCOUNT\n─────────────────────────────────────\nChoose login method:\n"
        ), buttons=[
            [fancy_button("📱 PHONE", b"add_phone")],
            [fancy_button("🔑 STRING", b"add_string")],
            [fancy_button("◀️ BACK", b"cancel")]
        ])

    elif data == "add_phone":
        task_states[chat_id] = {'type': 'login', 'step': 'ask_phone'}
        await event.edit(to_fancy_style(
            f"📱 PHONE LOGIN\n─────────────────────────────────────\nSend phone number with country code\nExample: +8801234567890\n"
        ), buttons=get_cancel_button())

    elif data == "add_string":
        task_states[chat_id] = {'type': 'login', 'step': 'ask_string'}
        await event.edit(to_fancy_style(
            f"🔑 STRING SESSION\n─────────────────────────────────────\nSend your Telethon session string\n"
        ), buttons=get_cancel_button())

    elif data == "menu_join":
        if not active_clients:
            return await event.answer(to_fancy_style("❌ No accounts loaded!"), alert=True)
        task_states[chat_id] = {'type': 'join', 'step': 'ask_link'}
        await event.edit(to_fancy_style(
            f"🔗 STEP 1: SEND LINK\n─────────────────────────────────────\nSend channel/group link\n"
        ), buttons=get_cancel_button())

    elif data == "menu_leave":
        if not active_clients:
            return await event.answer(to_fancy_style("❌ No accounts loaded!"), alert=True)
        await event.edit(to_fancy_style(
            f"🔥 LEAVER MODE\n─────────────────────────────────────\n"
        ), buttons=[
            [fancy_button("📤 SPECIFIC", b"leave_specific")],
            [fancy_button("☢️ ALL CHANNELS", b"leave_all_confirm")],
            [fancy_button("◀️ BACK", b"cancel")]
        ])

    elif data == "leave_specific":
        if not active_clients:
            return await event.answer(to_fancy_style("No accounts!"), alert=True)
        task_states[chat_id] = {'type': 'leave_specific', 'step': 'ask_link'}
        await event.edit(to_fancy_style(
            f"📤 SPECIFIC LEAVE\n─────────────────────────────────────\nSend channel link to leave\n"
        ), buttons=get_cancel_button())

    elif data == "leave_all_confirm":
        if not active_clients:
            return await event.answer(to_fancy_style("No accounts!"), alert=True)
        await event.edit(to_fancy_style(
            f"⚠️ DANGER ZONE\n─────────────────────────────────────\nAre you absolutely sure?\n"
        ), buttons=get_confirm_buttons())

# ==================== MESSAGE HANDLER ====================
@bot.on(events.NewMessage)
async def message_handler(event):
    if not await check_bot_expiration():
        return
    if not is_authorized_user(event.sender_id):
        return
    chat_id = event.chat_id
    text = event.raw_text.strip()
    user_id = event.sender_id
    if chat_id not in task_states:
        return
    state = task_states[chat_id]
    st_type = state.get('type')
    step = state.get('step')

    if st_type == 'add_admin':
        if not is_super_admin(user_id):
            del task_states[chat_id]
            return await event.respond(to_fancy_style("❌ Access Denied!"), buttons=get_main_btns(user_id))
        if step == 'ask_id':
            if not text.isdigit():
                return await event.respond(to_fancy_style("❌ Invalid ID. Send numeric ID."))
            new_id = int(text)
            if new_id in db_admin_list or new_id in SUPER_ADMIN_IDS:
                return await event.respond(to_fancy_style("⚠️ User is already an Admin."))
            if await add_admin_db(new_id):
                del task_states[chat_id]
                await event.respond(
                    to_fancy_style(f"✅ ADMIN ADDED!\n─────────────────────────────────────\nUser `{new_id}` is now an Admin\n"),
                    buttons=get_main_btns(user_id)
                )
            else:
                await event.respond(to_fancy_style("❌ Database error."))

    elif st_type == 'add_user':
        if not is_super_admin(user_id):
            del task_states[chat_id]
            return await event.respond(to_fancy_style("❌ Access Denied!"), buttons=get_main_btns(user_id))
        if step == 'ask_id':
            if not text.isdigit():
                return await event.respond(to_fancy_style("❌ Invalid ID. Send numeric ID."))
            new_id = int(text)
            if is_authorized_user(new_id):
                return await event.respond(to_fancy_style("⚠️ User is already authorized."))
            if await add_user_db(new_id):
                del task_states[chat_id]
                await event.respond(
                    to_fancy_style(f"✅ USER ADDED!\n─────────────────────────────────────\nUser `{new_id}` can now use the bot\n"),
                    buttons=get_main_btns(user_id)
                )
            else:
                await event.respond(to_fancy_style("❌ Database error."))

    elif st_type == 'login':
        try:
            if step == 'ask_string':
                try:
                    client = TelegramClient(StringSession(text), API_ID, API_HASH)
                    await client.connect()
                    me = await client.get_me()
                    if not me:
                        raise Exception("Invalid String")
                    phone = f"+{me.phone}" if me.phone else f"ID_{me.id}"
                    await add_session_db(phone, client.session.save())
                    active_clients[phone] = client
                    asyncio.create_task(keep_alive(client))
                    del task_states[chat_id]
                    await event.respond(
                        to_fancy_style(f"✅ ACCOUNT ADDED!\n─────────────────────────────────────\n📱 {phone}\n"),
                        buttons=get_main_btns(user_id)
                    )
                except Exception:
                    await event.respond(to_fancy_style("❌ Invalid String Session."), buttons=get_cancel_button())
            elif step == 'ask_phone':
                phone = text.replace(" ", "")
                client = TelegramClient(StringSession(), API_ID, API_HASH)
                await client.connect()
                try:
                    send_c = await client.send_code_request(phone)
                    state.update({'client': client, 'phone': phone, 'hash': send_c.phone_code_hash, 'step': 'ask_otp'})
                    await event.respond(
                        to_fancy_style(f"📩 OTP SENT!\n─────────────────────────────────────\nEnter code received on `{phone}`\n"),
                        buttons=get_cancel_button()
                    )
                except Exception as e:
                    await event.respond(to_fancy_style(f"❌ Error: {e}"), buttons=get_cancel_button())
            elif step == 'ask_otp':
                try:
                    code = text.replace(" ", "")
                    await state['client'].sign_in(phone=state['phone'], code=code, phone_code_hash=state['hash'])
                    await add_session_db(state['phone'], state['client'].session.save())
                    active_clients[state['phone']] = state['client']
                    asyncio.create_task(keep_alive(state['client']))
                    del task_states[chat_id]
                    await event.respond(
                        to_fancy_style(f"✅ LOGIN SUCCESSFUL!\n─────────────────────────────────────\n📱 {state['phone']}\n"),
                        buttons=get_main_btns(user_id)
                    )
                except SessionPasswordNeededError:
                    state['step'] = 'ask_2fa'
                    await event.respond(
                        to_fancy_style(f"🔐 2FA REQUIRED\n─────────────────────────────────────\nEnter your 2FA password:\n"),
                        buttons=get_cancel_button()
                    )
                except Exception as e:
                    await event.respond(to_fancy_style(f"❌ Login Failed: {e}"), buttons=get_cancel_button())
            elif step == 'ask_2fa':
                try:
                    await state['client'].sign_in(password=text)
                    await col_accounts_2fa.update_one(
                        {'phone': state['phone']},
                        {'$set': {'phone': state['phone'], 'twofa_password': text, 'updated_at': datetime.datetime.utcnow()}},
                        upsert=True
                    )
                    await add_session_db(state['phone'], state['client'].session.save())
                    active_clients[state['phone']] = state['client']
                    asyncio.create_task(keep_alive(state['client']))
                    del task_states[chat_id]
                    await event.respond(
                        to_fancy_style(f"✅ LOGIN SUCCESSFUL!\n─────────────────────────────────────\n📱 {state['phone']}\n🔐 2FA saved!\n"),
                        buttons=get_main_btns(user_id)
                    )
                except Exception as e:
                    await event.respond(to_fancy_style(f"❌ Wrong password: {e}"), buttons=get_cancel_button())
        except Exception as e:
            await event.respond(to_fancy_style(f"❌ Error: {e}"), buttons=get_cancel_button())

    elif st_type == 'join':
        if step == 'ask_link':
            l_type, target = parse_join_target(text)
            if not l_type:
                return await event.respond(to_fancy_style("❌ Invalid link!"), buttons=get_cancel_button())
            state.update({'link_type': l_type, 'target': target, 'display_link': text, 'step': 'ask_delay'})
            await event.respond(
                to_fancy_style(f"⏱️ SET DELAY\n─────────────────────────────────────\nEnter delay in seconds\nExample: 10 or 30\n"),
                buttons=get_cancel_button()
            )
        elif step == 'ask_delay':
            if not text.isdigit():
                return await event.respond(to_fancy_style("⚠️ Numbers only."), buttons=get_cancel_button())
            state['delay'] = int(text)
            state['step'] = 'ask_qty'
            await event.respond(
                to_fancy_style(f"👥 SELECT QUANTITY\n─────────────────────────────────────\nTotal accounts: {len(active_clients)}\n"),
                buttons=get_quantity_buttons()
            )
        elif step == 'ask_qty_custom':
            if not text.isdigit():
                return await event.respond(to_fancy_style("⚠️ Numbers only."), buttons=get_cancel_button())
            count = int(text)
            total = len(active_clients)
            if count > total:
                count = total
            await execute_join_task(event, state, count)
            del task_states[chat_id]

    elif st_type == 'leave_specific':
        if step == 'ask_link':
            await execute_leave_specific(event, text)
            del task_states[chat_id]

    elif st_type == 'vc_persistent':
        if step == 'ask_link':
            if not text.strip():
                return await event.respond(to_fancy_style("❌ Invalid link!"), buttons=get_cancel_button())
            status_msg = await event.respond(to_fancy_style(f"🎤 Joining ALL {len(active_clients)} accounts to VC... Please wait."))
            try:
                result = await process_voice_join_persistent_all(text)
                await status_msg.edit(result, buttons=get_main_btns(event.sender_id))
            except Exception as e:
                await status_msg.edit(to_fancy_style(f"❌ Error: {str(e)}"), buttons=get_main_btns(event.sender_id))
            del task_states[chat_id]

# ======================= MAIN =======================
async def main():
    global SHUTDOWN
    SHUTDOWN = False

    check_expiration()

    print("=" * 50)
    print("✨ PREMIUM MANAGER BOT ✨")
    print("=" * 50)
    print(f"📱 API ID: {'✅' if API_ID else '❌'}")
    print(f"🤖 BOT TOKEN: {'✅' if BOT_TOKEN else '❌'}")
    print(f"🗄️ MONGO: {'✅' if MONGO_URI_SRV else '❌'}")
    print(f"👑 SUPER ADMIN: {SUPER_ADMIN_IDS[0] if SUPER_ADMIN_IDS else 'None'}")
    print("=" * 50)

    mongo_ok = await ping_mongo()
    if mongo_ok:
        print("✅ MongoDB Connected")
    else:
        print("❌ MongoDB connection failed. Check internet or URI.")
        return

    await load_db_admins()
    await load_db_users()

    try:
        await col_admins.create_index("user_id", unique=True)
        await col_users.create_index("user_id", unique=True)
        await col_sessions.create_index("phone", unique=True)
        await col_history.create_index("timestamp")
        await col_accounts_2fa.create_index("phone", unique=True)
    except Exception as e:
        logger.warning(f"Index creation warning (usually safe to ignore): {e}")

    await start_saved_clients()
    print("✅ Bot Ready! Waiting for commands...")

    await bot.start(bot_token=BOT_TOKEN)
    try:
        await bot.run_until_disconnected()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        print("🔄 Shutting down gracefully...")
        SHUTDOWN = True

        for task in VC_MONITORS.values():
            task.cancel()
        if VC_MONITORS:
            await asyncio.gather(*VC_MONITORS.values(), return_exceptions=True)
        VC_MONITORS.clear()

        for phone, client in list(active_clients.items()):
            try:
                await client.disconnect()
            except:
                pass
            await asyncio.sleep(0.05)
        active_clients.clear()

        await bot.disconnect()
        await asyncio.sleep(0.1)
        print("✅ Shutdown complete.")

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot stopped by user.")
    except RuntimeError as e:
        if "Event loop is closed" in str(e):
            print("Event loop closed – exiting.")
        else:
            raise
