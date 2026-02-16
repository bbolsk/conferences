import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
from trading_assistant import get_focus
from datetime import datetime, timedelta


# Load environment variables
load_dotenv()
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')

# Create bot instance
intents = discord.Intents.default()
intents.message_content = True
intents.presences = True        # Enable presence intent (if needed)

bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    """Event handler for when bot successfully connects"""
    print(f'{bot.user} has connected to Discord!')

@bot.event
async def on_message(message):
    """Event handler for when a message is received"""
    # Ignore messages from the bot itself
    if message.author == bot.user:
        return
    
    #inspo channel
    if message.channel.id != 1326040061506097266:
        return

    # Process commands if message starts with command prefix
    await bot.process_commands(message)


async def send_long_message(ctx, message):
    """Helper function to send long messages in chunks"""
    # Discord has a 2000 character limit per message
    if len(message) > 2000:
        # Split message into chunks of 2000 characters
        chunks = [message[i:i+2000] for i in range(0, len(message), 2000)]
        for chunk in chunks:
            await ctx.send(chunk)
    else:
        await ctx.send(message)



async def get_all_messages(guild, days=21):
    """
    Fetches all messages from all channels and their threads within the specified number of days.

    Parameters:
        guild (discord.Guild): The guild (server) to fetch messages from.
        days (int): The number of days to look back. Default is 21 days.

    Returns:
        List[Tuple[str, str]]: A list of tuples where each tuple contains the channel name
                               and the concatenated text of messages in that channel.
    """
    result = []

    for channel in guild.text_channels:
        # earnings-transcript, docs, inspo
        if channel.id in [1320471051276386364, 1326040061506097266, 1324901389956153407] :
            continue

        # trade ideas
        elif channel.id in [1325277792790773832]:
            cutoff_date = datetime.now() - timedelta(days=3)
        else:
            cutoff_date = datetime.now() - timedelta(days=days)
        try:
            messages = []
            # Fetch messages from the channel
            async for message in channel.history(limit=None, after=cutoff_date, oldest_first=True):
                date_str = message.created_at.strftime("%Y-%m-%d %H:%M:%S")
                messages.append(f"{date_str}: {message.content}")
                
                # If the message starts a thread, fetch messages from the thread
                if message.thread:
                    thread = message.thread
                    async for thread_message in thread.history(limit=None, after=cutoff_date, oldest_first=True):
                        thread_date_str = thread_message.created_at.strftime("%Y-%m-%d %H:%M:%S")
                        messages.append(f"{thread_date_str} (Thread - {thread.name}): {thread_message.content}")

            # Concatenate messages for the channel
            concatenated_text = "\n".join(messages)
            result.append((channel.name, concatenated_text))
        except Exception as e:
            print(f"An error occurred with channel {channel.name}: {str(e)}")

    return result




@bot.command(name='focus')
async def focus_all(ctx, days: int = 3):
    """
    Command to fetch all messages from all channels in the last `days` days.

    Parameters:
        ctx (discord.ext.commands.Context): The context of the command.
        days (int): The number of days to look back. Default is 21 days.
    """
    try:
        guild = ctx.guild
        result = await get_all_messages(guild, days)
        result_text = "\n".join(f"{header}\t{text}" for header, text in result)
        focus = get_focus(result_text)
        await send_long_message(ctx, focus)
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

def run_discord_bot():
    """Function to start the Discord bot"""
    bot.run(DISCORD_TOKEN)

if __name__ == "__main__":
    run_discord_bot()