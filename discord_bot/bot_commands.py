import discord, asyncio, logging, db_helpers, key_utils
from discord.ext import commands
from time import time
from discord_bot import nordrest_scraper, provschema_scraper, helpers, ai_utils
from datetime import datetime, timedelta, date
DAG_NAMN = ["Nulldag", "Måndag", "Tisdag", "Onsdag", "Torsdag", "Fredag", "Lördag", "Söndag"]

db = db_helpers.init_db()


HELP = """GTG utils
`?mat <resturang>`: visa maten på en viss resturang
`?meny <resturang>`: visa veckans meny för en resturang
`?prov`: visa kommande prov
`?help`: visa hjälp
`?idag`: visa maten idag på båda resturanger
`?imorgon`: visa maten imorgon på båda resturanger
`?link`: länka ditt konto och öppna hemsidan
`?starta_dnd` : gör en vanlig server till en DnD-server (admin)
`?avsluta_dnd` : gör en DnD-server till en vanlig server (admin)
`?be_om_svar <datum>` : be alla vars status är okänd en viss dag om ett svar
`?propaganda` : kolla om något är propaganda

`<resturang>` kan vara `träffpunkten`, `höjden` eller lämnas tomt för träffpunkten
"""

last_command = 0
last_ai_command = 0

COOLDOWN = 10
AI_COOLDOWN = 20

def init_bot() -> commands.Bot:
    intents = discord.Intents.default()
    intents.message_content = True
    intents.members = True


    bot: commands.Bot = commands.Bot(command_prefix='?', intents=intents, help_command=None)
    allowed_mentions = discord.AllowedMentions(everyone = True)

    @bot.event
    async def on_command_error(ctx, error):
        if isinstance(error, commands.CommandNotFound):
            await ctx.send(f"Okänt kommando. Använd `{bot.command_prefix}help` för att se tillgänliga kommandon.")
        else:
            raise error

    @bot.event
    async def on_ready():
        logging.info(f'Logged in! ({bot.user})')

    async def cooldown(ctx: discord.ext.commands.Context) -> bool:
        global last_command
        if ctx.channel.name != "commands":
            await ctx.send("Kör kommandot i #commands istället")
            return True

        if (time() - last_command) < COOLDOWN:
            await ctx.send(f"Spamma inte komandot! (vänta {str(int(COOLDOWN + last_command - time()))} sekunder)")
            return True

        last_command = time()
        return False

    @bot.command()
    async def mat(ctx, resturang: str | None):
        if await cooldown(ctx): return

        embed = (await asyncio.gather(asyncio.to_thread(nordrest_scraper.get_food, resturang)))[0]
        await ctx.send(embed=embed)


    @bot.command()
    async def meny(ctx, resturang: str | None):
        if await cooldown(ctx): return

        for i in range(5):
            # Vi använder inte gather här, eftersom cachen är mer effektiv
            embed = (await asyncio.gather(asyncio.to_thread(nordrest_scraper.get_food, resturang, i)))[0]
            await ctx.send(embed=embed)

    @bot.command()
    async def idag(ctx):
        if await cooldown(ctx): return

        dag = datetime.now().isocalendar().weekday
        if dag > 5: # det är helg
            await ctx.send(embed=helpers.error("Idag är inte en arbetsdag"))
            return

        embed = (await asyncio.gather(asyncio.to_thread(nordrest_scraper.get_food, "träffpunkten")))[0]
        await ctx.send(embed=embed)

        embed = (await asyncio.gather(asyncio.to_thread(nordrest_scraper.get_food, "höjden")))[0]
        await ctx.send(embed=embed)

    @bot.command()
    async def imorgon(ctx):
        if await cooldown(ctx): return

        dag = datetime.now().isocalendar().weekday  # vi subtraherar inte
        if dag > 4:
            await ctx.send(embed=helpers.error("Imorgon är inte en arbetsdag"))
            return
        if dag == 7:
            await ctx.send(embed=helpers.error("Nästa veckas meny är inte publicerad än!"))
            return

        embed = (await asyncio.gather(asyncio.to_thread(
            nordrest_scraper.get_food, "träffpunkten", dag)))[0]
        await ctx.send(embed=embed)

        embed = (await asyncio.gather(asyncio.to_thread(
            nordrest_scraper.get_food, "höjden", dag)))[0]
        await ctx.send(embed=embed)

    @bot.command()
    async def prov(ctx):
        if await cooldown(ctx): return

        embed = (await asyncio.gather(asyncio.to_thread(provschema_scraper.get_prov)))[0]
        await ctx.send(embed=embed)

    @bot.command()
    async def resistance(ctx: discord.ext.commands.Context):
        await ctx.message.delete()
        author = ctx.author
        await author.send("Join the resistance!\nhttps://discord.gg/njz24tQ6Uh")

    @bot.command()
    async def svartamarknaden(ctx: discord.ext.commands.Context):
        await ctx.message.delete()
        author = ctx.author
        await author.send("Berätta inte för någon...\nhttps://svartamarknaden.borstell.dev/")

    @bot.command()
    async def edvinsschenanigans(ctx: discord.ext.commands.Context):
        await ctx.message.delete()
        author = ctx.author
        await author.send("Gå och dö, https://edvinshemsida.cv/")

    @bot.command()
    async def link(ctx: discord.ext.commands.Context):
        token = key_utils.make_jwt(ctx.author.id, timedelta(days=7))
        await ctx.author.send(
            f"Länka ditt konto [här](https://gtg-utils-production.up.railway.app/link/?token={token}) (Upphör om 7 dagar)"
        )

    # DnD

    @bot.command()
    @commands.has_permissions(administrator=True)
    async def starta_dnd(ctx: discord.ext.commands.Context):
        if not ctx.guild:
            await ctx.send(embed=helpers.error("Skicka medelandet i en server!"))
            return
        gid = ctx.guild.id
        dbl = db.read()
        if str(gid) in dbl["day-statuses"]:
            await ctx.send(embed=helpers.error("Denna server är redan en DnD-server!"))
            return
        dbl["day-statuses"][str(gid)] = {}
        db.write(dbl)
        await ctx.send("DnD initialiserades i denna server!")

    @starta_dnd.error
    async def starta_dnd_error(ctx, error):
        if isinstance(error, commands.CheckFailure):
            await ctx.send(embed=helpers.error("Du har inte admin!"))


    @bot.command()
    @commands.has_permissions(administrator=True)
    async def avsluta_dnd(ctx: discord.ext.commands.Context):
        if not ctx.guild:
            await ctx.send(embed=helpers.error("Skicka medelandet i en server!"))
            return
        gid = ctx.guild.id
        dbl = db.read()
        if not (str(gid) in dbl["day-statuses"]):
            await ctx.send(embed=helpers.error("Denna server är inte en DnD-server!"))
            return
        del dbl["day-statuses"][str(gid)]
        db.write(dbl)
        await ctx.send("DnD avslutades i denna server!")

    @avsluta_dnd.error
    async def avsluta_dnd_error(ctx, error):
        if isinstance(error, commands.CheckFailure):
            await ctx.send(embed=helpers.error("Du har inte admin!"))

    @bot.command()
    async def be_om_svar(ctx: discord.ext.commands.Context, day_: str):
        if not ctx.guild:
            await ctx.send(embed=helpers.error("Skicka medelandet i en server!"))
            return
        if await cooldown(ctx): return
        try:
            day = date.fromisoformat(day_)
        except ValueError:
            await ctx.send(embed=helpers.error("Ogiltigt datumsformat (ska vara yyyy-mm-dd)"))
            return
        gid = ctx.guild.id
        dbl = db.read()
        if not (str(gid) in dbl["day-statuses"]):
            await ctx.send(embed=helpers.error("Denna server är inte en DnD-server!"))
            return
        server = dbl["day-statuses"][str(gid)]
        if not (day.isoformat() in server):
            await ctx.send(embed=helpers.error("Dagen existerar inte i tidsplaneraren"))
            return

        if day < date.today():
            await ctx.send(embed=helpers.error("Dagen har redan inträffat"))
            return

        count = 0

        for uid, status in dbl["day-statuses"][str(gid)][day.isoformat()].items():
            if status == "❓":
                u = ctx.guild.get_member(int(uid))
                if u is None: continue
                if u.bot: continue
                token = key_utils.make_jwt(u.id, timedelta(days=7))
                count += 1
                await u.send(f"Du har inte svarat på hurvida du kan spela DnD " + \
                             f"{DAG_NAMN[day.isocalendar().weekday]} den {day.isoformat()}. " + \
                             f"Svara [här](https://gtg-utils-production.up.railway.app/link/?token={token}). \n" + \
                             f"-# Efterfrågades av {ctx.author.nick if ctx.author.nick else ctx.author.display_name}")

        await ctx.send(f"Bad om svar av {str(count)} medlämmar.")


    """@bot.command()
    async def propaganda(ctx: discord.ext.commands.Context):
        global last_ai_command

        if not ctx.message.reference:
            await ctx.send("Du måste svara på ett medelande för att använda kommandot")
            return

        if (time() - last_ai_command) < AI_COOLDOWN:
            await ctx.send(f"Spamma inte komandot! (vänta {str(int(AI_COOLDOWN + last_ai_command - time()))} sekunder)")
            return
        last_ai_command = time()

        message = ctx.message.reference.resolved.content

        prob = (await asyncio.gather(asyncio.to_thread(ai_utils.is_capitalist, message)))[0]
        if prob > 0.6:
            await ctx.send(f"Detta är kapitalistisk propaganda! ({str(round(prob * 100, 1))}% kapitalism)")
            await ctx.message.reference.resolved.delete()
        else:
            await ctx.send(f"Detta är objektiv sanning! ({str(round(prob * 100, 1))}% kapitalism)")
    """

    @bot.command()
    async def är_emil_värdefull(ctx):
        await ctx.send("Ja.")


    @bot.command()
    async def help(ctx):
        if await cooldown(ctx): return
        await ctx.send(HELP)

    return bot
