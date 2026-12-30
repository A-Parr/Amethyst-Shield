# Amethyst Shield
A staff-only moderation bot for Mama Bear's Server and the Amethyst Guardians.

## Discord setup
1. Create an application at https://discord.com/developers/applications and create its bot. Keep its token private.
2. Install the bot into your server with bot and applications.commands scopes. Select View Channels, Send Messages, Embed Links, Moderate Members, Kick Members and Ban Members. Do NOT grant Administrator. Privileged intents are not required.
3. Drag the bot role above ordinary members and any roles it is expected to moderate. Keep it below protected senior staff where possible.
4. Enable Discord Developer Mode. Copy the server ID, authorized staff role ID(s), and private log channel ID. Create #guardian-mod-logs if needed. Deny @everyone View Channel. Allow only authorized staff and the bot to see it. Review all role/user channel overrides: the bot checks @everyone but cannot guarantee no other unintended role has access.
5. Staff need both an authorized role and the relevant Discord permission (Moderate Members for warn/mute/history/guide/case, Kick Members for kick, Ban Members for ban/unban). The owner bypasses the staff-role requirement, but protected accounts, equal/higher roles, and bots cannot be targeted. Discord's command permissions can additionally hide /mod from members in Server Settings > Integrations.

## Railway setup
Upload/extract these files at the root of a GitHub repository. Connect the repository to a new Railway service; the Dockerfile starts the bot. Set these service variables:
- DISCORD_TOKEN: bot token (never post it in Discord or a public repo)
- GUILD_ID: your server ID
- STAFF_ROLE_IDS: comma-separated role IDs, e.g. moderator and administrator
- MOD_LOG_CHANNEL_ID: private moderation-log text channel ID
- DB_PATH: /data/moderation.sqlite3

Attach a persistent volume mounted at /data. Use one replica only. Redeploy and look for "Amethyst Shield is online" in logs. No public domain is needed. The slash command group syncs only to the configured server.

## Commands
| Command | Purpose |
|---|---|
| /mod guide situation | Suggested proportional response; never takes action |
| /mod warn member reason | Records warning and attempts a private DM |
| /mod mute member minutes reason | Native timeout, 1 to 40,320 minutes (28 days) |
| /mod unmute member reason | Removes active timeout |
| /mod kick member reason confirm | Removes member; invite can permit return |
| /mod ban member reason confirm | Blocks return; preserves message history |
| /mod unban user_id reason confirm | Removes existing ban |
| /mod history user_id page | Staff-only history, five entries per page |
| /mod case number | Staff-only detailed case |

Kick, ban and unban require confirm=True. Warnings are recorded even if DMs are closed. A warning is not an automatic strike toward removal. The guide does not inspect messages, use AI, or punish members. Case reasons should be factual, brief, and free of unnecessary sensitive details. Do not include medical information or private conversations in the log. Keep records private, restrict admin access and establish a retention/review policy.

## Before using on real members
Test with a consenting low-role test account: warning, timeout and early removal, kicked test account then rejoin, ban and unban, no-confirm action, unauthorized staff and higher-role rejection, case history, private log. Restart to check persistence. If a command is interrupted, a pending case may indicate that Discord already applied the action; inspect Discord's audit log and member state before retrying. If a log post fails after action, SQLite retains the case. Restoring service from backup may lose later records. Native timeouts expire server-side even while the bot is offline.

## Checks
Run python -m unittest test_bot_logic.py and python -m py_compile bot.py storage.py policy.py locally. The bot requires a real Discord token, permissions and a test guild for end-to-end validation. Do not use a production server to experiment with punitive commands.
