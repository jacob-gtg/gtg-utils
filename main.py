import os, logging, sys, asyncio, jwt, discord
import discord_bot.bot_commands
from quart import Quart, render_template, request, url_for, redirect
from functools import wraps

JWT_SECRET = os.getenv("JWT_SECRET")
ALGORITHM = "HS256"

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stdout,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# Loggaren är vibe-ad, if it works, it works
class InfoToDebugFilter(logging.Filter):
    def __init__(self, target_logger: logging.Logger):
        super().__init__()
        self.target_logger = target_logger

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno == logging.INFO:
            record.levelno = logging.DEBUG
            record.levelname = "DEBUG"
        return record.levelno >= self.target_logger.getEffectiveLevel()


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

    # Åter igen, vibat
    info_to_debug = InfoToDebugFilter(app.logger)
    for logger_name in ("hypercorn.access", "quart.serving"):
        logger = logging.getLogger(logger_name)
        logger.addFilter(info_to_debug)
        for handler in logger.handlers:
            handler.addFilter(info_to_debug)

@app.after_serving
async def stop_bot():
    await bot.close()


async def get_user_safely(user_id: int):
    user = bot.get_user(user_id)
    if user is None:
        try:
            user = await bot.fetch_user(user_id)
        except discord.NotFound:
            return None
    return user

def requires_auth(f):
    @wraps(f)
    async def wrapper(*args):
        session_cookie = request.cookies.get("session")
        try:
            decoded_payload = jwt.decode(session_cookie, JWT_SECRET, algorithms=[ALGORITHM])
            return await f(*args, payload=decoded_payload)
        except jwt.ExpiredSignatureError:
            return redirect(url_for(
                "error", error="Din session har gått ut. Använd ?link för att logga in igen."))
        except jwt.InvalidTokenError:
            return redirect(url_for(
                "error", error="Ogiltig session. Använd ?link för att logga in igen."))

    return wrapper

def pass_login_message(f):
    @wraps(f)
    async def wrapper(*args):
        session_cookie = request.cookies.get("session")
        if session_cookie is None:
            return await f(*args, login_message="Inte inloggad")
        try:
            decoded_payload = jwt.decode(session_cookie, JWT_SECRET, algorithms=[ALGORITHM])
            if "sub" in decoded_payload:
                return await f(
                    *args,
                    login_message="Inloggad som: " + \
                                  (await get_user_safely(int(decoded_payload.get("sub")))).name
                )

            return await f(*args, login_message="Inte inloggad")

        except Exception as e:
            logging.exception(e)
            return await f(*args, login_message="Inte inloggad")

    return wrapper


# Router
@app.route("/")
@pass_login_message
async def index(login_message=""):
    return await render_template("index.html", login_message=login_message)

@app.route("/error/")
@pass_login_message
async def error(login_message=""):
    return await render_template(
        "error.html",
        error=request.args.get("error"),
        login_message=login_message
    )

@app.route("/link/")
async def link():
    resp = redirect(url_for("index"))
    resp.set_cookie("session", request.args.get("token", default=""))
    return resp

@app.route("/logout/")
async def logout():
    resp = redirect(url_for("index"))
    resp.delete_cookie("session")
    return resp

