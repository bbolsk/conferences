import discord
from discord.ext import commands
import os


class BaseDiscordBot:
    def __init__(self, command_prefix='!', intents=None):
        """Initialize the base bot with common configurations."""
        if intents is None:
            intents = discord.Intents.default()
            intents.message_content = True
            intents.presences = True

        self.bot = commands.Bot(command_prefix=command_prefix, intents=intents)
        self.configure_bot()

    def configure_bot(self):
        """Set up event handlers and utility functions."""
        @self.bot.event
        async def on_ready():
            """Event handler for when the bot connects."""
            print(f'{self.bot.user} has connected to Discord!')

        @self.bot.event
        async def on_message(message):
            """Event handler for when a message is received."""
            if message.author == self.bot.user:
                return

            await self.bot.process_commands(message)

    async def send_long_message(self, ctx, message):
        """Helper function to send long messages in chunks."""
        if len(message) > 2000:
            chunks = [message[i:i + 2000] for i in range(0, len(message), 2000)]
            for chunk in chunks:
                await ctx.send(chunk)
        else:
            await ctx.send(message)

    def run(self):
        """Run the bot."""
        token = os.getenv("DISCORD_TOKEN")
        if not token:
            raise EnvironmentError("DISCORD_TOKEN environment variable not set.")
        self.bot.run(token)


class EarningsBot(BaseDiscordBot):
    def __init__(self, command_prefix='!', intents=None):
        """Initialize the earnings bot with specific commands."""
        super().__init__(command_prefix, intents)
        self.add_commands()

    def add_commands(self):
        """Add specific commands for the earnings bot."""
        @self.bot.command(name='get')
        async def get_transcripts(ctx):
            """[SYM] Download transcripts for a given company."""
            try:
                symbol = ctx.message.content.split()[1]
                print(f"Getting transcripts for {symbol}")
                links = get_transcript(symbol)
                sents = analyze_transcript_sentiments()
                for i, sent_dict in enumerate(sents):
                    sent_dict['link'] = links[i]
                    sent_dict['pos_ratio'] = round(sent_dict['sentiment']['positive_pct'] / (sent_dict['sentiment']['negative_pct'] + 1e-7), 1)
                tmp = [f"{sent['link']} pos_ratio: {sent['pos_ratio']}" for sent in sents]
                await ctx.send("\n".join(tmp))
            except Exception as e:
                await ctx.send(f"An error occurred: {str(e)}")

        @self.bot.command(name='ask')
        async def ask_question(ctx):
            """[QUESTION] Type any question to ask of the documents."""
            try:
                question = ' '.join(ctx.message.content.split()[1:])
                answer = ask_transcript(question)
                await self.send_long_message(ctx, answer)
            except Exception as e:
                await ctx.send(f"An error occurred: {str(e)}")

        @self.bot.command(name='qasum')
        async def qa_summary(ctx):
            """Summarize the latest Q&A section."""
            try:
                question = ("What were the biggest changes in the analysts' focus during the Q&A call, "
                            "for the latest quarter compared to previous quarters? "
                            "And how did the company respond? At the very end, summarize the tone of the analysts' questions.")
                answer = ask_transcript(question)
                await self.send_long_message(ctx, answer)
                await self.handle_followup_questions(ctx, answer, 2)  # 2 follow-up questions
            except Exception as e:
                await ctx.send(f"An error occurred: {str(e)}")

        # Add other commands similarly...

    async def handle_followup_questions(self, ctx, previous_answer, n: int):
        """Handles asking and responding to follow-up questions."""
        for i in range(n):
            follow_up_question = get_followup_question(previous_answer)
            await self.send_long_message(ctx, f"Follow-Up Question #{i + 1}: **{follow_up_question}**")
            answer_followup = ask_transcript(follow_up_question)
            await self.send_long_message(ctx, answer_followup)
            previous_answer = answer_followup


# Entry Point
if __name__ == "__main__":
    intents = discord.Intents.default()
    intents.message_content = True

    bot = EarningsBot(command_prefix='!', intents=intents)
    bot.run()
