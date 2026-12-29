import asyncio
import sqlite3
import os
import re
import psycopg
import subprocess
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message
import requests

# Yangi Bot Tokeningizni shu yerga yozing
TOKEN ="9149851939:AAEEW7uqfspRVNt8y64PtEmnBqQMDYHjKDE"
# Ixtiyoriy: Google Safe Browsing API kaliti (bo'lsa qo'ying, bo'lmasa bo'sh qoldiring)
SAFE_BROWSING_API_KEY = ""

bot = Bot(token=TOKEN)
dp = Dispatcher()
DATABASE_URL = "postgresql://safebeatbot_db_user:I5iejZWz6Qwe9lk0lBvKVJ9kuF3jY5HW@dpg-dcpa7ami0phs73cb471g-a/safebeatbot_db"

def get_conn():
  if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL muhit o'zgaruvchisi topilmadi")
  return psycopg.connect(DATABASE_URL)


def init_db():
  with get_conn() as conn:
    with conn.cursor() as cur:
      cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    first_name TEXT,
                    username TEXT
                )
            """)
    conn.commit()


def save_user(user_id: int, first_name: str | None, username: str | None):
  with get_conn() as conn:
    with conn.cursor() as cur:
      cur.execute(
          """
                INSERT INTO users (user_id, first_name, username)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                    first_name = EXCLUDED.first_name,
                    username = EXCLUDED.username
                """,
          (user_id, first_name, username),
      )
    conn.commit()
    conn = sqlite3.connect("bot.db")
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO users (user_id, first_name, username) VALUES (?, ?, ?)",
        (user_id, first_name, username)
    )
    conn.commit()
    conn.close()

init_db()

URL_PATTERN = re.compile(r"https?://[^\s]+", re.IGNORECASE)


def check_website(url: str) -> str:
    # 1. Google Safe Browsing API bo'lsa, avval undan tekshiradi
    if SAFE_BROWSING_API_KEY:
        api_url = f"https://safebrowsing.googleapis.com/v4/threatMatches:find?key={SAFE_BROWSING_API_KEY}"
        body = {
            "client": {"clientId": "safebeat-bot", "clientVersion": "1.0"},
            "threatInfo": {
                "threatTypes": [
                    "MALWARE",
                    "SOCIAL_ENGINEERING",
                    "UNWANTED_SOFTWARE",
                    "POTENTIALLY_HARMFUL_APPLICATION",
                ],
                "platformTypes": ["ANY_PLATFORM"],
                "threatEntryTypes": ["URL"],
                "threatEntries": [{"url": url}],
            },
        }
        try:
            res = requests.post(api_url, json=body, timeout=10).json()
            if res.get("matches"):
                return (
                    f"⚠️ **Xavfli sayt aniqlandi!**\n"
                    f"Link: `{url}`\n"
                    f"Bu saytga kirmaslikni tavsiya qilaman."
                )
        except Exception:
            pass

    # 2. Oddiy texnik tekshiruv
    issues = []
    if url.lower().startswith("http://"):
        issues.append("Sayt `https://` emas, `http://` ishlatmoqda (ma'lumotlar shifrlanmasligi mumkin).")
    if re.search(r"https?://\d+\.\d+\.\d+\.\d+", url):
        issues.append("Domen o'rniga IP-manzil ishlatilgan.")
    if len(url) > 100:
        issues.append("Link juda uzun (ba'zan shubhali yo'naltirishlarda ishlatiladi).")

    try:
        r = requests.get(url, timeout=8, allow_redirects=True)
        conn_text = f"Ulanish holati: `{r.status_code}`"
    except Exception:
        conn_text = "Saytga to'g'ridan-to'g'ri ulanib bo'lmadi."

    if issues:
        problems = "\n".join(f"• {item}" for item in issues)
        return (
            f"⚠️ **Shubhali belgilar aniqlandi!**\n"
            f"Link: `{url}`\n"
            f"{problems}\n"
            f"{conn_text}"
        )

    return (
        f"🛡 **Sayt hozircha xavfsiz ko‘rinadi**\n"
        f"Link: `{url}`\n"
        f"{conn_text}\n"
        f"_Eslatma: 100% kafolat bo‘lmaydi, shaxsiy ma'lumot kiritishda ehtiyot bo‘ling._"
    )


def create_slowed_and_concert(src_file: str, slowed_file: str, concert_file: str) -> None:
    # Slowed variant: tezlik pasayadi (0.82x) va ohang chuqurlashadi
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            src_file,
            "-af",
            "asetrate=44100*0.82,aresample=44100",
            slowed_file,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Concert variant: aks-sado (echo) effekti qo'shiladi
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            src_file,
            "-af",
            "aecho=0.8:0.88:60|120:0.4|0.25",
            concert_file,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
@dp.message(CommandStart())
async def start_cmd(message: Message) -> None:
    save_user(message.from_user.id, message.from_user.first_name, message.from_user.username)
    await message.answer(
        "Assalomu alaykum! **SafeBeat** botiga xush kelibsiz! 👋\n\n"
        "Men ikkita ishni qila olaman:\n"
        "🛡️ **Sayt xavfsizligi:** Menga sayt linkini (`https://...`) tashlang – "
        "xavfli yoki xavfsizligini aytib beraman.\n"
        "🎧 **Musiqa (Concert & Slowed):** Menga musiqa (`MP3` / `audio`) tashlang – "
        "**Slowed** va **Concert** variantlarini yasab beraman.\n\n"
        "Hoziroq link yoki musiqa yuboring!",
        parse_mode="Markdown",
    )

@dp.message(F.audio)
async def audio_handler(message: Message) -> None:
    msg = await message.answer("🎧 Musiqa qabul qilindi, **Slowed** va **Concert** tayyorlanmoqda...", parse_mode="Markdown")

    prefix = f"tmp_{message.from_user.id}_{message.message_id}"
    orig_path = f"{prefix}_orig.mp3"
    slowed_path = f"{prefix}_slowed.mp3"
    concert_path = f"{prefix}_concert.mp3"

    try:
        tg_file = await bot.get_file(message.audio.file_id)
        await bot.download_file(tg_file.file_path, destination=orig_path)

        await asyncio.to_thread(create_slowed_and_concert, orig_path, slowed_path, concert_path)

        await message.answer_audio(FSInputFile(slowed_path), caption="🐢 **Slowed** variant", parse_mode="Markdown")
        await message.answer_audio(FSInputFile(concert_path), caption="🏟 **Concert** variant", parse_mode="Markdown")
    except Exception:
        await message.answer("❌ Musiqani o‘zgartirishda xatolik chiqdi. Kompyuterda `ffmpeg` o‘rnatilganini tekshiring.")
    finally:
        for path in (orig_path, slowed_path, concert_path):
            if os.path.exists(path):
                os.remove(path)
        await msg.delete()


@dp.message(F.text)
async def text_handler(message: Message) -> None:
    found = URL_PATTERN.search(message.text)
    if not found:
        await message.answer(
            "Saytni tekshirish uchun `https://...` ko‘rinishida link yuboring yoki musiqa jo‘nating.",
            parse_mode="Markdown",
        )
        return

    url = found.group(0)
    wait = await message.answer("🔎 Sayt tekshirilmoqda...", parse_mode="Markdown")
    verdict = await asyncio.to_thread(check_website, url)
    await wait.edit_text(verdict, parse_mode="Markdown")


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())