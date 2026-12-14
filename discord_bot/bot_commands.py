import discord, asyncio, logging, db_helpers, key_utils, random, dateparser
from discord.ext import commands
from time import time
from discord_bot import nordrest_scraper, provschema_scraper, helpers, ai_utils
from datetime import datetime, timedelta, date
from typing import Literal, Any
from collections.abc import Callable, Iterable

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
COOLDOWN = 5

def find_first(l: Iterable, p: Callable[..., bool]) -> Any:
    for item in l:
        if p(item): return item
    return None

def init_bot() -> commands.Bot:
    intents: discord.Intents = discord.Intents.default()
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
        logging.info(f"Logged in! ({bot.user})")
        synced = await bot.tree.sync()
        logging.info(f"Synced {len(synced)} command(s)")

    @bot.event
    async def on_reaction_add(reaction: discord.Reaction, user):
        if not ("Acceptera genom att reagera med" in reaction.message.content): return

        mentioned_users: list[discord.Member] = reaction.message.mentions
        reaction = find_first(
            reaction.message.reactions,
            lambda r: r.emoji == "✅"
        )
        if reaction is None: return
        assert isinstance(reaction, discord.Reaction)

        if not (set(mentioned_users + [bot.user]).issubset(
                set(
                    [x async for x in reaction.users()]
                )
        )): return

        timeout_time_ = find_first(["30s", "1m", "2m", "5m", "10m", "1 dag (💀)", "1 vecka (💀💀💀)"], lambda x: x in reaction.message.content)
        timeout_time = {
            "30s": timedelta(seconds=30),
            "1m": timedelta(minutes=1),
            "2m": timedelta(minutes=2),
            "5m": timedelta(minutes=5),
            "10m": timedelta(minutes=10),
            "1 dag (💀)": timedelta(days=1),
            "1 vecka (💀💀💀)": timedelta(days=7),
        }[timeout_time_]

        await reaction.remove(bot.user)

        unlucky_user: discord.Member = random.choice(mentioned_users)
        await reaction.message.reply(
            f"{unlucky_user.mention} förlorade timeout-duellen och blir timeoutad {timeout_time_}"
        )
        try:
            await unlucky_user.timeout(timeout_time, reason="Förlorade en timeout-duell")
        except discord.Forbidden:
            await reaction.message.channel.send("Nvm, grabben är admin")


    async def cooldown(ctx: discord.ext.commands.Context, tvinga_commands=True) -> bool:
        global last_command
        if ctx.channel.name != "commands" and tvinga_commands:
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

    @bot.tree.command(name="link", description="Länka dit konto")
    async def link(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        token = key_utils.make_jwt(interaction.user.id, timedelta(days=7))
        await interaction.user.send(
            f"Länka ditt konto [här](https://gtg-utils-production.up.railway.app/link/?token={token})\n" +
             "(Upphör om 7 dagar)"
        )

        await interaction.delete_original_response()

    @bot.tree.command(
        name="konfigurera-tidsplanerare",
        description="Aktivera eller deaktivera tidsplaneraren i denna server"
    )
    @commands.has_permissions(administrator=True)
    async def konfigurera_tidsplanerare(
            interaction: discord.Interaction,
            handling: Literal["Aktivera", "Deaktivera"]
    ):
        if not interaction.guild:
            await interaction.response.send_message(embed=helpers.error("Skicka medelandet i en server!"))
            return

        gid = interaction.guild.id
        dbl = db.read()
        if str(gid) in dbl["day-statuses"]: # Är dnd-server
            if handling == "Aktivera":
                await interaction.response.send_message(
                    embed=helpers.error("Denna server är redan en DnD-server!")
                )
            elif handling == "Deaktivera":
                del dbl["day-statuses"][str(gid)]
                db.write(dbl)
                await interaction.response.send_message("DnD avslutades i denna server!")
        else: # Är inte
            if handling == "Aktivera":
                dbl["day-statuses"][str(gid)] = {}
                db.write(dbl)
                await interaction.response.send_message("DnD initialiserades i denna server!")
            elif handling == "Deaktivera":
                await interaction.response.send_message(
                    embed=helpers.error("Denna server är inte en DnD-server!")
                )

    @konfigurera_tidsplanerare.error
    async def starta_dnd_error(ctx, error):
        if isinstance(error, commands.CheckFailure):
            await ctx.send(embed=helpers.error("Du har inte admin!"))

    @bot.tree.command(
        name="be-om-svar",
        description="Be om ett svar från alla som inte svarat (datum skrivs i natuligt språk)"
    )
    async def be_om_svar(interaction: discord.Interaction, datum: str):
        if not interaction.guild:
            await interaction.response.send_message(embed=helpers.error("Skicka medelandet i en server!"))
            return
        try:
            day = dateparser.parse(datum, settings={"PREFER_DATES_FROM": "future"}).date()
        except Exception:
            await interaction.response.send_message(embed=helpers.error("Ogiltigt datumsformat"))
            return
        gid = interaction.guild.id
        dbl = db.read()
        if not (str(gid) in dbl["day-statuses"]):
            await interaction.response.send(embed=helpers.error("Denna server är inte en DnD-server!"))
            return
        server = dbl["day-statuses"][str(gid)]
        if not (day.isoformat() in server):
            await interaction.response.send_message(embed=helpers.error("Dagen existerar inte i tidsplaneraren"))
            return

        if day < date.today():
            await interaction.response.send_message(embed=helpers.error("Dagen har redan inträffat"))
            return

        count = 0

        for uid, status in dbl["day-statuses"][str(gid)][day.isoformat()].items():
            if status == "❓":
                u = interaction.guild.get_member(int(uid))
                if u is None: continue
                if u.bot: continue
                token = key_utils.make_jwt(u.id, timedelta(days=7))
                count += 1
                await u.send(f"Du har inte svarat på hurvida du kan spela DnD " + \
                             f"{DAG_NAMN[day.isocalendar().weekday]} den {day.isoformat()}. " + \
                             f"Svara [här](https://gtg-utils-production.up.railway.app/link/?token={token}). \n" + \
                             "-# Efterfrågades av " + (interaction.user.nick if interaction.user.nick
                                else interaction.user.display_name))

        await interaction.response.send_message(f"Bad om svar av {str(count)} medlämmar.")

    async def _analysera_propaganda(message: discord.Message):
        if message.thread is None:
            thread = await message.create_thread(name="Politisk Analys")
        else:
            thread = message.thread

        resp = (await asyncio.gather(asyncio.to_thread(ai_utils.classify_message, message.content)))[0]
        await thread.send(resp)

    @bot.command()
    async def propaganda(ctx: discord.ext.commands.Context):
        await ctx.send("Använd `Högerklick > Appar > GTD > Propaganda` istället")

    @bot.tree.context_menu(name="propaganda")
    async def quote_message(interaction: discord.Interaction, message: discord.Message):
        await interaction.response.defer(ephemeral=True)
        await _analysera_propaganda(message)
        await interaction.delete_original_response()

    @bot.tree.command(name="timeout-duell", description="Utmana någon till en timeout-duell")
    async def timeout_duell(
            interaction: discord.Interaction,
            member: discord.Member,
            tid: Literal["30s", "1m", "2m", "5m", "10m", "1 dag (💀)", "1 vecka (💀💀💀)"]
    ):
        if member.id == bot.user.id:
            await interaction.response.send_message(
                f"{interaction.user.mention} försökte utmana mig till en timeout-duell, " +
                "vem tror du att du är :skull:"
            )
            return

        resp: discord.InteractionCallbackResponse = await interaction.response.send_message(
            f"{interaction.user.mention} har utmanat {member.mention} till en timeout-duell!\n" +
            f"Förloraren blir timeoutad {tid}. Acceptera genom att reagera med :white_check_mark:!"
        )

        assert isinstance(resp.resource, discord.InteractionMessage)
        await resp.resource.add_reaction("✅")

    @bot.command()
    async def help(ctx):
        if await cooldown(ctx): return
        await ctx.send(HELP)

    return bot
