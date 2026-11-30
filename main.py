import os, logging, sys, asyncio, jwt, discord, datetime, db_helpers
import discord_bot.bot_commands
from quart import Quart, render_template, request, url_for, redirect
from functools import wraps
from itertools import filterfalse

DAG_NAMN = ["Nulldag", "Måndag", "Tisdag", "Onsdag", "Torsdag", "Fredag", "Lördag", "Söndag"]

JWT_SECRET = os.getenv("JWT_SECRET")
# DEV_MODE = bool(os.getenv("DEV"))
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

# Initiera databas
db = db_helpers.init_db()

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

async def get_user_safely(user_id: int) -> discord.User:
    user = bot.get_user(user_id)
    if user is None:
        try:
            user = await bot.fetch_user(user_id)
        except discord.NotFound:
            raise IndexError(f"User with id {user_id} not found")
    return user

def requires_auth(f):
    @wraps(f)
    async def wrapper(*args, **kwargs):
        session_cookie = request.cookies.get("session")
        if session_cookie is None:
            redirect(url_for(
                "error", error="Du är inte inloggad. Använd ?link för att logga in igen."))
        try:
            decoded_payload = jwt.decode(session_cookie, JWT_SECRET, algorithms=[ALGORITHM])
            return await f(*args, **kwargs, payload=decoded_payload)
        except jwt.ExpiredSignatureError:
            return redirect(url_for(
                "error", error="Din session har gått ut. Använd ?link för att logga in igen."))
        except jwt.InvalidTokenError:
            return redirect(url_for(
                "error", error="Ogiltig session. Använd ?link för att logga in igen."))

    return wrapper

def pass_login_message(f):
    @wraps(f)
    async def wrapper(*args, **kwargs):
        session_cookie = request.cookies.get("session")
        if session_cookie is None:
            return await f(*args, **kwargs, login_message="Inte inloggad")
        try:
            decoded_payload = jwt.decode(session_cookie, JWT_SECRET, algorithms=[ALGORITHM])
            if "sub" in decoded_payload:
                return await f(
                    *args,
                    **kwargs,
                    login_message="Inloggad som: " + \
                                  (await get_user_safely(int(decoded_payload.get("sub")))).name
                )

            return await f(*args, **kwargs, login_message="Inte inloggad")

        except jwt.ExpiredSignatureError:
            return redirect(url_for("logout"))
        except jwt.InvalidTokenError:
            return redirect(url_for("logout"))

    return wrapper


# Router
@app.route("/")
@pass_login_message
async def index(login_message):
    return await render_template("index.html", login_message=login_message)

@app.route("/error/")
@pass_login_message
async def error(login_message):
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

@app.route("/dnd/")
@requires_auth
@pass_login_message
async def dnd_list(payload, login_message):
    await bot.wait_until_ready()
    user: discord.User = await get_user_safely(int(payload["sub"]))

    mutual: list = list(user.mutual_guilds)
    print(mutual)

    dnd_servrar = list(filterfalse(
        lambda u: not (str(u.id) in db.read().keys()), mutual)
    )

    return await render_template(
        "dnd.html",
        dnd_servrar=dnd_servrar,
        login_message=login_message
    )


@app.route("/dnd/<string:gid>/")
@requires_auth
@pass_login_message
async def dnd_server(gid, payload, login_message):
    await bot.wait_until_ready()

    dbl = db.read()
    guild: discord.Guild = bot.get_guild(int(gid))
    today = datetime.date.today()
    day_delta = datetime.timedelta(days=1)
    days_num = 28
    uid = payload["sub"]
    my_status = None

    for day in (today + day_delta * i for i in range(days_num)):
        if not (day.isoformat() in dbl[str(gid)].keys()):
            dbl[str(gid)][day.isoformat()] = {member.nick if member.nick else member.display_name: "❓"
                                              for member in filterfalse(
                                            lambda x: x.bot, guild.members)}

        #for member in filterfalse(lambda x: x.bot, guild.members):
        #    if str(member.id) == uid:
        #        my_statusdbl[str(gid)][day.isoformat()][member.nick if member.nick else member.display_name]


    days = [
        (x, DAG_NAMN[x.isocalendar().weekday], dbl[str(gid)][x.isoformat()])
         for x in (today + day_delta * i for i in range(days_num))
    ]

    db.write(dbl)

    return await render_template(
        "dnd_server.html",
        login_message=login_message,
        days=days,
        start_col = today.isocalendar().weekday,
        gid=gid
    )

@app.route("/dnd/<string:gid>/set_status/<string:day>/")
@requires_auth
async def set_status(payload, gid, day):
    dbl = db.read()
    guild: discord.Guild = bot.get_guild(int(gid))
    member = guild.get_member(int(payload["sub"]))
    name = member.nick if member.nick else member.display_name
    status = request.args.get("status")
    if not (status in ["✅", "❓", "❌"]):
        return redirect(url_for("error", error="Du försökte hacka din jävla jävel"))
    dbl[str(gid)][day][name] = status
    db.write(dbl)
    return redirect(url_for("dnd_server", gid=gid))
