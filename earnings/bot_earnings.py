import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
from transcript_researcher import ask_transcript, analyze_transcript_sentiments, get_followup_question
from transcript_finder import get_transcript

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
    
    #earnings transcript
    if message.channel.id != 1320471051276386364:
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


async def handle_followup_questions(ctx, previous_answer, n: int):
    """Handles the asking and responding to follow-up questions."""
    for i in range(n):

        follow_up_question = get_followup_question(previous_answer)        
        await send_long_message(ctx, f"Follow-Up Question #{i + 1}: **{follow_up_question}**")
        
        answer_followup = ask_transcript(follow_up_question)
        await send_long_message(ctx, answer_followup)
        
        previous_answer = answer_followup

@bot.command(name='get')
async def analyze_earnings(ctx):
    """[SYM] download trasncrits for given company"""
    try:
        symbol = ctx.message.content.split()[1]
        print(f"getting transcripts for {symbol}")
        links = get_transcript(symbol)
        sents = analyze_transcript_sentiments()
        for i, sent_dict in enumerate(sents):
            sent_dict['link'] = links[i]
            sent_dict['pos_ratio'] = round(sent_dict['sentiment']['positive_pct'] / (sent_dict['sentiment']['negative_pct']+.0000001), 1)
        tmp = [f"{sent['link']} pos_ratio: {sent['pos_ratio']}" for sent in sents]
        await ctx.send("\n".join(tmp))

    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")



@bot.command(name='ask')
async def analyze_earnings(ctx):
    """[QUESTION] type any question to ask of the documents"""
    try:
        question = ' '.join(ctx.message.content.split()[1:])
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

@bot.command(name='getfollowupq')
async def followup(ctx):
    """generate a follow up question to ask"""
    try:
        # Fetch the last 2 messages (the command and the message before it)
        async for message in ctx.channel.history(limit=2):
            # The second message should be the one right before the command was sent
            if message.author != ctx.bot.user:
                previous_message = message
                break

        if previous_message:
            followup = get_followup_question(previous_message)
            await ctx.send(f"FollowUp Question: **{followup}**")
        else:
            await ctx.send("Could not find the message before the command.")

    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

@bot.command(name='followup')
async def followup(ctx):
    """Ask an automated follow up question"""
    try:
        # Fetch the last 2 messages (the command and the message before it)
        async for message in ctx.channel.history(limit=2):
            # The second message should be the one right before the command was sent
            if message.author == ctx.bot.user:
                previous_message = message
                break

        if previous_message:
            print(previous_message.content)
            await handle_followup_questions(ctx, previous_message.content, 1)
        else:
            await ctx.send("Could not find the message before the command.")

    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

@bot.command(name='qasum')
async def analyze_earnings(ctx):
    """Summarize latest Q&A section"""
    try:
        question = "what were the biggest changes in the analysts focus during the QA call, for the latest quarter compared to previous quarters? And how did the company respond? At the very end, summarize the tone of the analyst's questions."
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)

        await handle_followup_questions(ctx, answer, 2) # 2 follow-up questions
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

@bot.command(name='products')
async def analyze_earnings(ctx):
    """Get list of company's products and services"""
    try:
        question="list and explain the specific products and/or services that attribute to the company's revenue, in order of importance. if possible, include any revenue numbers from the latest quarter associated with those products/services"
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)

        #await handle_followup_questions(ctx, answer, 2) # 2 follow-up questions
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")


@bot.command(name='surprise')
async def analyze_earnings(ctx):
    """Recent quarter performane, versus previous expectations/guidance"""
    try:
        question = "how did performance in the most recent quarter compare to expectations and previous guidance, if at all?"
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")


@bot.command(name='change')
async def analyze_earnings(ctx):
    """Significant quarter over quarter changes"""
    try:
        question = "what were the most significant changes to the company's revenue this quarter compared to last quarter? Do not focus on financial metrics, but rather strategy and business plans."
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

@bot.command(name='guide')
async def analyze_earnings(ctx):
    """search transcript for comments on forward guidance"""
    try:
        question = "for each quarter transcript, give the exact text where the company talks about guidance for the following quarter"
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")



@bot.command(name='guiderev')
async def analyze_earnings(ctx):
    """summarize quarterly guidance and revenue for the company over the last year"""
    try:
        question = "for each quarter, focus on the company's discussion about total sales or revenue. for each quarter, list what the current revenue/sales results were, as well as what was guided by the company in the previous call."
        answer = ask_transcript(question)
        await send_long_message(ctx, answer)
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")


@bot.command(name='metrics')
async def analyze_earnings(ctx):
    """generate pretty table for metrics in last quarter"""
    try:
        question = "generate a pretty table of financial metrics, the columns are each quarter and the rows are financial metrics provided (revenue, prev rev guidance, cost, margin, etc)"
        answer = ask_transcript(question)
        print(answer)
        await send_long_message(ctx, f"'''{answer}'''")
    except Exception as e:
        await ctx.send(f"An error occurred: {str(e)}")

def run_discord_bot():
    """Function to start the Discord bot"""
    bot.run(DISCORD_TOKEN)

if __name__ == "__main__":
    run_discord_bot()
