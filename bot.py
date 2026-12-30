import os
import logging
from datetime import timedelta
import discord
from discord import app_commands
from storage import Cases
from policy import GUIDANCE, valid_reason, parse_id

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("guardian")
TOKEN = os.environ["DISCORD_TOKEN"]
GUILD_ID = int(os.environ["GUILD_ID"])
STAFF_ROLE_IDS = {int(x.strip()) for x in os.environ["STAFF_ROLE_IDS"].split(",") if x.strip()}
LOG_CHANNEL_ID = int(os.environ["MOD_LOG_CHANNEL_ID"])
if not STAFF_ROLE_IDS:
    raise RuntimeError("Configure STAFF_ROLE_IDS.")
store = Cases(os.getenv("DB_PATH", "/data/moderation.sqlite3"))
NO_MENTIONS = discord.AllowedMentions.none()
GUILD = discord.Object(id=GUILD_ID)

class Guardian(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default(), allowed_mentions=NO_MENTIONS)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.tree.add_command(mod, guild=GUILD)
        synced = await self.tree.sync(guild=GUILD)
        log.info("Synced %s command group(s) for guild %s", len(synced), GUILD_ID)

bot = Guardian()
mod = app_commands.Group(name="mod", description="Amethyst Shield staff moderation tools")

async def reply(i, message, embed=None):
    kw = dict(content=message, embed=embed, ephemeral=True, allowed_mentions=NO_MENTIONS)
    if i.response.is_done():
        await i.followup.send(**kw)
    else:
        await i.response.send_message(**kw)

async def require_staff(i, permission="moderate_members"):
    if i.guild is None or i.guild.id != GUILD_ID or not isinstance(i.user, discord.Member):
        await reply(i, "This command is available only in the configured server.")
        return False
    if i.user.id != i.guild.owner_id and not STAFF_ROLE_IDS.intersection(r.id for r in i.user.roles):
        await reply(i, "This command is restricted to authorized staff.")
        return False
    if not getattr(i.user.guild_permissions, permission, False):
        await reply(i, "You do not have the Discord permission required for this action.")
        return False
    return True

async def target_ok(i, target, permission):
    if target.id in (i.user.id, i.guild.owner_id, bot.user.id) or target.bot:
        await reply(i, "You cannot moderate yourself, the server owner, or bots with this command.")
        return False
    if i.user.id != i.guild.owner_id and target.top_role >= i.user.top_role:
        await reply(i, "This member has an equal or higher role than yours.")
        return False
    me = i.guild.me
    if target.top_role >= me.top_role:
        await reply(i, "Move the bot role above this member’s highest role before using this command.")
        return False
    if target.guild_permissions.administrator:
        await reply(i, "Administrator accounts are protected by this bot.")
        return False
    if permission and not getattr(me.guild_permissions, permission, False):
        await reply(i, "The bot is missing the required Discord permission.")
        return False
    return True

async def get_log(i):
    channel = i.guild.get_channel(LOG_CHANNEL_ID)
    if not isinstance(channel, discord.TextChannel):
        await reply(i, "Moderation is paused: configure a valid private staff log channel.")
        return None
    perms = channel.permissions_for(i.guild.me)
    if channel.permissions_for(i.guild.default_role).view_channel or not (perms.view_channel and perms.send_messages and perms.embed_links):
        await reply(i, "Moderation is paused: the log channel must be private, and I need View Channel, Send Messages and Embed Links.")
        return None
    return channel

def case_embed(row):
    e = discord.Embed(title=f"Moderation case #{row['id']} • {row['action'].replace('_',' ').title()}", color=0x9B72CF)
    e.add_field(name="Member", value=f"<@{row['target']}> • `{row['target']}`", inline=False)
    e.add_field(name="Staff", value=f"<@{row['moderator']}>", inline=True)
    e.add_field(name="Outcome", value=row["status"], inline=True)
    e.add_field(name="Reason", value=row["reason"], inline=False)
    if row["duration"] is not None:
        e.add_field(name="Duration", value=f"{row['duration']} minute(s)", inline=True)
    if row["note"]:
        e.add_field(name="Note", value=row["note"][:1000], inline=False)
    e.set_footer(text=row["created"])
    return e

async def execute(i, target, action, reason, permission, minutes=None, confirm=True):
    if not await require_staff(i, permission or "moderate_members"):
        return
    if not confirm:
        await reply(i, "No action taken. Set confirm to True only after checking the member and reason.")
        return
    if not valid_reason(reason):
        await reply(i, "Provide a clear reason of 1–250 characters.")
        return
    await i.response.defer(ephemeral=True, thinking=True)
    channel = await get_log(i)
    if channel is None:
        return
    if action == "unban":
        if not i.guild.me.guild_permissions.ban_members:
            await reply(i, "The bot needs Ban Members.")
            return
        try:
            entry = await i.guild.fetch_ban(discord.Object(id=target))
            target = entry.user
        except discord.NotFound:
            await reply(i, "That user is not currently banned.")
            return
    else:
        # Refresh member and moderator state before executing rather than trusting stale options.
        try:
            target = await i.guild.fetch_member(target.id)
            current_staff = await i.guild.fetch_member(i.user.id)
        except discord.NotFound:
            await reply(i, "The member or staff account is no longer in this server.")
            return
        if current_staff.id != i.guild.owner_id and (not STAFF_ROLE_IDS.intersection(r.id for r in current_staff.roles) or not getattr(current_staff.guild_permissions, permission or "moderate_members", False) or target.top_role >= current_staff.top_role):
            await reply(i, "Your current permissions or role hierarchy do not allow this action.")
            return
        if not await target_ok(i, target, permission):
            return
        if action == "unmute" and not target.is_timed_out():
            await reply(i, "This member does not have an active timeout.")
            return
    case = store.start(i.guild.id, target.id, i.user.id, action, reason.strip(), minutes)
    audit = f"Amethyst Shield #{case} | staff {i.user.id} | {reason.strip()}"
    note = ""
    try:
        if action == "warn":
            # The warning remains recorded even when the user's DMs are closed.
            try:
                await target.send(f"Moderation warning from **{i.guild.name}** (case #{case}).\nReason: {reason.strip()}\nPlease review the server rules. You may contact staff through the server's established process if you have questions.", allowed_mentions=NO_MENTIONS)
                note = "Warning delivered by DM."
            except discord.HTTPException:
                note = "Warning recorded; DM could not be delivered."
        elif action == "mute":
            await target.timeout(timedelta(minutes=minutes), reason=audit)
        elif action == "unmute":
            await target.timeout(None, reason=audit)
        elif action == "kick":
            await target.kick(reason=audit)
        elif action == "ban":
            await i.guild.ban(target, reason=audit, delete_message_seconds=0)
        elif action == "unban":
            await i.guild.unban(target, reason=audit)
        else:
            raise RuntimeError("Unknown moderation action.")
    except discord.HTTPException as exc:
        store.finish(case, "failed", f"Discord rejected the request (HTTP {exc.status}); verify current member state.")
        try:
            await channel.send(embed=case_embed(store.get(i.guild.id, case)), allowed_mentions=NO_MENTIONS)
        except discord.HTTPException:
            log.warning("Failed to post case %s", case)
        await reply(i, f"Case #{case}: Discord did not confirm success. Check permissions and the member's current state.")
        return
    store.finish(case, "completed", note)
    try:
        await channel.send(embed=case_embed(store.get(i.guild.id, case)), allowed_mentions=NO_MENTIONS)
        extra = ""
    except discord.HTTPException:
        log.warning("Case %s completed but log post failed", case)
        extra = " • Private channel post failed; the case is still in the database."
    await reply(i, f"Case #{case} completed: {action}. {note}{extra}")

@mod.command(name="warn", description="Record a rule warning and attempt to notify the member privately")
async def warn(i: discord.Interaction, member: discord.Member, reason: str):
    await execute(i, member, "warn", reason, None)

@mod.command(name="mute", description="Temporarily restrict a member using Discord timeout")
async def mute(i: discord.Interaction, member: discord.Member, minutes: app_commands.Range[int,1,40320], reason: str):
    await execute(i, member, "mute", reason, "moderate_members", minutes)

@mod.command(name="unmute", description="Remove a member's active timeout")
async def unmute(i: discord.Interaction, member: discord.Member, reason: str):
    await execute(i, member, "unmute", reason, "moderate_members")

@mod.command(name="kick", description="Remove a member; they can return with a valid invite")
async def kick(i: discord.Interaction, member: discord.Member, reason: str, confirm: bool):
    await execute(i, member, "kick", reason, "kick_members", confirm=confirm)

@mod.command(name="ban", description="Ban a member while preserving their existing messages")
async def ban(i: discord.Interaction, member: discord.Member, reason: str, confirm: bool):
    await execute(i, member, "ban", reason, "ban_members", confirm=confirm)

@mod.command(name="unban", description="Lift a ban using the user's Discord ID")
async def unban(i: discord.Interaction, user_id: str, reason: str, confirm: bool):
    if not await require_staff(i, "ban_members"):
        return
    try:
        target = parse_id(user_id)
    except ValueError as e:
        await reply(i, str(e))
        return
    await execute(i, target, "unban", reason, "ban_members", confirm=confirm)

@mod.command(name="history", description="View a member's recorded moderation history by Discord ID")
async def history(i: discord.Interaction, user_id: str, page: app_commands.Range[int,1,10000]=1):
    if not await require_staff(i):
        return
    try:
        target = parse_id(user_id)
    except ValueError as e:
        await reply(i, str(e))
        return
    rows = store.history(i.guild.id,target,page)
    e = discord.Embed(title=f"Moderation history • page {page}", description=f"User ID: `{target}`", color=0x9B72CF)
    for row in rows:
        e.add_field(name=f"#{row['id']} • {row['action']} • {row['status']}", value=f"{row['created']}\n{row['reason']}",inline=False)
    if not rows:
        e.description += "\nNo cases on this page."
    await reply(i,None,e)

@mod.command(name="case", description="View a full moderation case by its number")
async def case(i: discord.Interaction, number: app_commands.Range[int,1,2147483647]):
    if not await require_staff(i):
        return
    row = store.get(i.guild.id,number)
    if row is None:
        await reply(i,"Case not found.")
    else:
        await reply(i,None,case_embed(row))

@mod.command(name="guide", description="Get proportionate moderation guidance; no action is taken")
@app_commands.choices(situation=[app_commands.Choice(name=n,value=v) for n,v in [
    ("Minor or first-time rule violation","minor"),("Repeated rule violation","repeated"),
    ("Escalating disruption","disruptive"),("Severe harmful behavior","severe"),("Emotional distress without a rule violation","distress")]])
async def guide(i: discord.Interaction, situation: app_commands.Choice[str]):
    if not await require_staff(i):
        return
    title, detail = GUIDANCE[situation.value]
    e=discord.Embed(title=title,description=detail,color=0x9B72CF)
    e.set_footer(text="Guidance only • Staff must review evidence and decide independently.")
    await reply(i,None,e)

@bot.tree.error
async def on_error(i, error):
    log.error("Command error: %s", type(getattr(error,"original",error)).__name__)
    try:
        await reply(i,"The command ended unexpectedly. Check the member's current state and case history before retrying.")
    except discord.HTTPException:
        pass

@bot.event
async def on_ready():
    log.info("Amethyst Shield is online as %s", bot.user)

if __name__ == "__main__":
    bot.run(TOKEN, log_handler=None)
