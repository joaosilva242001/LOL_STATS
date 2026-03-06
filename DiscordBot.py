import os
import threading
import asyncio
import discord
from discord.ext import commands
from flask import Flask

from Stats_Engine import get_lol_stats

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
RIOT_API_KEY = os.getenv("RIOT_API_KEY")
PORT = int(os.getenv("PORT", 8000))

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN not found in environment variables.")

if not RIOT_API_KEY:
    raise ValueError("RIOT_API_KEY not found in environment variables.")

# ---------------- WEB SERVER FOR HEALTH CHECK ----------------

app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is running!", 200

@app.route("/health")
def health():
    return "OK", 200


def run_web():
    app.run(host="0.0.0.0", port=PORT)


# ---------------- DISCORD BOT ----------------

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Bot connected as {bot.user}")


@bot.command()
async def lolstats(ctx, username, tag):
    await ctx.send("Analyzing last 20 Solo/Duo games...")

    try:
        stats = await asyncio.to_thread(
            get_lol_stats,
            username,
            tag,
            RIOT_API_KEY
        )
        await ctx.send(stats)

    except Exception as e:
        await ctx.send("Error while analyzing stats.")
        print("BOT ERROR:", e)


if __name__ == "__main__":
    web_thread = threading.Thread(target=run_web, daemon=True)
    web_thread.start()

    bot.run(DISCORD_TOKEN)