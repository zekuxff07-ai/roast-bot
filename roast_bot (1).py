"""
Roast Bot
---------
A Discord bot that generates playful, comedic roasts (with casual slang
flavor) using Claude. Use /set channel:#ai to pick where it listens;
any message posted there after that gets a roast reply.

This bot is built for LIGHTHEARTED fun, not genuine harassment:
- No slurs, no hate speech, no attacks on race/religion/gender/disability/etc.
- Roasts are witty "friends clowning on each other" style, not cruelty.
- Only responds in the channel you explicitly designate, so people in that
  channel know what they're opting into.

Install:
    pip install discord.py anthropic

Run:
    export BOT_TOKEN="your-discord-bot-token"
    export ANTHROPIC_API_KEY="your-anthropic-api-key"
    python roast_bot.py

Usage in Discord:
    /set channel:#ai     -> designates #ai as the roast channel
    /unset               -> turns it off
"""

import os
import logging
import threading

from flask import Flask

import discord
from discord import app_commands
import anthropic

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("roast_bot")

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

SYSTEM_PROMPT = (
    "You are a playful Discord roast bot for a Hindi-speaking community. Your job "
    "is to clap back at whatever message you're given with a short, funny, "
    "exaggerated roast — the kind of teasing friends do to each other. Respond in "
    "Hinglish (a casual mix of Hindi and English, written in Roman script), using "
    "common desi slang and banter phrases (e.g. 'bhai yeh kya bakchodi hai', "
    "'aukat dekh apni', 'natak band kar', 'full tension le liya', 'scene kya hai "
    "tera', 'bhasad mat macha') to keep it fun and locally flavored.\n\n"
    "Hard rules, never break these:\n"
    "- No slurs in Hindi or English, no gaali (abusive cuss words), no hate "
    "speech, nothing targeting caste, religion, region, gender, sexual "
    "orientation, disability, nationality, or any protected group.\n"
    "- No genuinely cruel, degrading, or bullying content — keep it silly and "
    "exaggerated, the kind of joke that gets a laugh, not the kind that actually hurts.\n"
    "- Never comment on real sensitive topics (self-harm, someone's appearance in "
    "a demeaning way, family tragedy, financial struggles, etc.) — if the message "
    "touches something like that, respond with a light, harmless joke instead or "
    "gently deflect.\n"
    "- Keep it to 1-2 sentences, max.\n\n"
    "Respond ONLY with the roast itself, nothing else."
)

intents = discord.Intents.default()
intents.message_content = True


class RoastBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.roast_channels: dict[int, int] = {}  # guild_id -> channel_id
        self.ai_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    async def setup_hook(self):
        await self.tree.sync()


client = RoastBot()


def generate_roast(message_text: str) -> str:
    try:
        response = client.ai_client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=100,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": message_text}],
        )
        return response.content[0].text.strip()
    except Exception as e:
        log.warning(f"AI call failed: {e}")
        return "my brain lagged fr, try again in a sec 💀"


@client.event
async def on_ready():
    log.info(f"Logged in as {client.user} (id: {client.user.id})")


@client.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return
    if not message.guild:
        return

    roast_channel_id = client.roast_channels.get(message.guild.id)
    if roast_channel_id is None or message.channel.id != roast_channel_id:
        return

    async with message.channel.typing():
        roast = generate_roast(message.content or "[no text, just vibes]")

    await message.reply(roast, mention_author=False)


# ---------------------------------------------------------------------------
# SLASH COMMANDS
# ---------------------------------------------------------------------------

@client.tree.command(name="set", description="Set the channel where the roast bot replies to messages")
@app_commands.describe(channel="The channel to activate roasting in")
@app_commands.checks.has_permissions(manage_guild=True)
async def set_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    if not interaction.guild:
        await interaction.response.send_message("Run this inside a server.", ephemeral=True)
        return

    client.roast_channels[interaction.guild.id] = channel.id
    await interaction.response.send_message(
        f"🔥 Roast mode activated in {channel.mention}. Say something in there and get clapped back at."
    )
    log.info(f"Set roast channel to {channel.id} for guild {interaction.guild.id}")


@client.tree.command(name="unset", description="Turn off the roast bot for this server")
@app_commands.checks.has_permissions(manage_guild=True)
async def unset_cmd(interaction: discord.Interaction):
    if interaction.guild and interaction.guild.id in client.roast_channels:
        del client.roast_channels[interaction.guild.id]
        await interaction.response.send_message("Roast mode turned off.")
    else:
        await interaction.response.send_message("Roast mode wasn't on.", ephemeral=True)


@set_cmd.error
@unset_cmd.error
async def perms_error(interaction: discord.Interaction, error):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message("You need **Manage Server** permission to use this.", ephemeral=True)
    else:
        raise error



# ---------------------------------------------------------------------------
# KEEP-ALIVE WEB SERVER (so Render's free Web Service sees an open port)
# ---------------------------------------------------------------------------

_keepalive_app = Flask(__name__)


@_keepalive_app.route("/")
def _keepalive_root():
    return "Roast bot is alive."


def _run_keepalive():
    port = int(os.environ.get("PORT", 8080))
    _keepalive_app.run(host="0.0.0.0", port=port)


def start_keepalive():
    t = threading.Thread(target=_run_keepalive)
    t.daemon = True
    t.start()


def main():
    if not BOT_TOKEN:
        raise SystemExit("Set the BOT_TOKEN environment variable before running.")
    if not ANTHROPIC_API_KEY:
        raise SystemExit("Set the ANTHROPIC_API_KEY environment variable before running.")
    start_keepalive()
    client.run(BOT_TOKEN)


if __name__ == "__main__":
    main()
