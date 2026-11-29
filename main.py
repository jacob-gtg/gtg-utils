import os, logging, sys, asyncio
import discord_bot.bot_commands
from quart import Quart

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stdout,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# Initiera bot
bot = discord_bot.bot_commands.init_bot()

# Initiera Quart
app = Quart(__name__)

async def bot_wrapper():
    try:
        await bot.start(os.environ["DISCORD_TOKEN"])
    except Exception:
        logging.exception("Bot crashed")
        raise

# Hantera på/avstängning
@app.before_serving
async def start_bot():
    app.bot_task = asyncio.create_task(bot.start(os.environ["BOT_TOKEN"]))

@app.after_serving
async def stop_bot():
    await bot.close()

@app.route("/")
async def index():
    return "ok"


