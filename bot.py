import sqlite3
import logging
from aiogram import Bot, Dispatcher, executor, types
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# ==========================================
# ⚙️ SOZLAMALAR
# ==========================================
API_TOKEN = '8503468475:AAEPtdaCvqbzOeFqdswFySfkCz2zGrfWK74' 
ADMIN_ID = 6601936722 # O'z ID raqamingiz
CHANNEL_USER = "@salikhkino" 
ADMIN_USER = "@clousiy"
# ==========================================

logging.basicConfig(level=logging.INFO)
storage = MemoryStorage()
bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot, storage=storage)

# --- FSM HOLATLARI ---
class AddMovie(StatesGroup):
    waiting_for_video = State()
    waiting_for_code = State()
    waiting_for_caption = State()

# --- DATABASE ---
def db_init():
    conn = sqlite3.connect('movies.db')
    cursor = conn.cursor()
    # Jadvalni yangidan, 3ta ustun bilan yaratamiz
    cursor.execute('''CREATE TABLE IF NOT EXISTS movies 
                      (code TEXT PRIMARY KEY, file_id TEXT, caption TEXT)''')
    conn.commit()
    conn.close()

db_init()

# --- TUGMACHALAR ---
user_menu = ReplyKeyboardMarkup(resize_keyboard=True)
user_menu.row(KeyboardButton("🔍 Kino qidirish"), KeyboardButton("📜 Kinolar ro'yxati"))
user_menu.row(KeyboardButton("🌟 Premium"), KeyboardButton("👨‍💻 Admin"))

admin_menu = ReplyKeyboardMarkup(resize_keyboard=True)
admin_menu.row(KeyboardButton("➕ Kino qo'shish"), KeyboardButton("📊 Statistika"))
admin_menu.row(KeyboardButton("⬅️ Bosh menyu"))

# --- OBUNA TEKSHIRISH ---
async def check_sub(user_id):
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USER, user_id=user_id)
        return member.status not in ['left', 'kicked']
    except: return False

# --- KINO QO'SHISH (ADMIN) ---
@dp.message_handler(lambda message: message.text == "➕ Kino qo'shish" or message.text == "/add", state="*")
async def start_adding(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await AddMovie.waiting_for_video.set()
        cancel_kb = ReplyKeyboardMarkup(resize_keyboard=True).add("❌ Bekor qilish")
        await message.answer("🎬 Kinoni yuboring (Video fayl yoki Forward):", reply_markup=cancel_kb)

@dp.message_handler(state=AddMovie.waiting_for_video, content_types=['video', 'document'])
async def process_video(message: types.Message, state: FSMContext):
    file_id = message.video.file_id if message.video else message.document.file_id
    await state.update_data(video_id=file_id)
    await AddMovie.waiting_for_code.set()
    await message.answer("🔢 Endi kino uchun KOD kiriting:")

@dp.message_handler(state=AddMovie.waiting_for_code)
async def process_code(message: types.Message, state: FSMContext):
    await state.update_data(movie_code=message.text)
    await AddMovie.waiting_for_caption.set()
    await message.answer("📝 Kino uchun tavsif (caption) yuboring:")

@dp.message_handler(state=AddMovie.waiting_for_caption)
async def process_caption(message: types.Message, state: FSMContext):
    data = await state.get_data()
    try:
        conn = sqlite3.connect('movies.db')
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO movies VALUES (?, ?, ?)", 
                       (data['movie_code'], data['video_id'], message.text))
        conn.commit()
        conn.close()
        await state.finish()
        await message.answer(f"✅ Kino saqlandi!\nKod: {data['movie_code']}", reply_markup=admin_menu)
    except Exception as e:
        await message.answer(f"Xatolik: {e}")

# --- START VA ASOSIY MENYU ---
@dp.message_handler(commands=['start'], state="*")
async def start_cmd(message: types.Message):
    if await check_sub(message.from_user.id):
        await message.answer(f"Salom {message.from_user.first_name}! Kino kodini yuboring.", reply_markup=user_menu)
    else:
        btn = InlineKeyboardMarkup().add(InlineKeyboardButton("Kanalga a'zo bo'lish", url=f"https://t.me/{CHANNEL_USER[1:]}"))
        btn.add(InlineKeyboardButton("Tekshirish ✅", callback_data="check"))
        await message.answer(f"Hech qanday kodlarsiz yuqori sifatda filmlarni tomosha qiling: {CHANNEL_USER}\n\nBotdan foydalanish uchun kanalga a'zo bo'ling!", reply_markup=btn)

@dp.message_handler(commands=['admin'], state="*")
async def admin_panel(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("Admin paneli:", reply_markup=admin_menu)

# --- XABARLAR ---
@dp.message_handler(state="*")
async def handle_msg(message: types.Message):
    user_id = message.from_user.id
    text = message.text

    if not await check_sub(user_id): return await start_cmd(message)

    if text == "📜 Kinolar ro'yxati":
        conn = sqlite3.connect('movies.db')
        cursor = conn.cursor()
        cursor.execute("SELECT code FROM movies")
        rows = cursor.fetchall()
        conn.close()
        res = "🎬 **Kinolar ro'yxati:**\n\n" + ", ".join([r[0] for r in rows]) if rows else "Baza bo'sh."
        await message.answer(res)

    elif text == "🌟 Premium":
        await message.answer("💎 **Premium Kanal**\n\n✅ 1000+ filmlar\n✅ Yuqori sifat (HD)\n💰 Narxi: 7.000 so'm\n\nMurojaat: " + ADMIN_USER)

    elif text == "👨‍💻 Admin":
        await message.answer(f"Admin bilan bog'lanish: {ADMIN_USER}")

    elif text == "⬅️ Bosh menyu" or text == "❌ Bekor qilish":
        await message.answer("Bosh menyu:", reply_markup=user_menu)

    elif text == "📊 Statistika" and user_id == ADMIN_ID:
        conn = sqlite3.connect('movies.db')
        count = conn.execute("SELECT count(*) FROM movies").fetchone()[0]
        conn.close()
        await message.answer(f"Bazadagi kinolar soni: {count} ta")

    else:
        # Kod orqali qidirish
        conn = sqlite3.connect('movies.db')
        cursor = conn.cursor()
        cursor.execute("SELECT file_id, caption FROM movies WHERE code=?", (text.strip(),))
        res = cursor.fetchone()
        conn.close()
        if res:
            await bot.send_video(user_id, res[0], caption=f"{res[1]}\n\n🍿 @salikhkino")
        elif not text.startswith('/'):
            await message.answer("Kino topilmadi ❌")

@dp.callback_query_handler(text="check", state="*")
async def check_c(call: types.CallbackQuery):
    if await check_sub(call.from_user.id):
        await call.message.delete()
        await call.message.answer("Xush kelibsiz!", reply_markup=user_menu)
    else:
        await call.answer("A'zo bo'lmadingiz! ❌", show_alert=True)

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)