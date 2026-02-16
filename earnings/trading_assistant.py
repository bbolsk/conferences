from services.chatgpt import OpenAIBase
import re
import nltk
import pandas as pd
import matplotlib.pyplot as plt
import os

agent = OpenAIBase()
def get_focus(channel_text:str):
    question = f"You are a trading assistant. Here is the a journal of a trader's thoughts: {channel_text}. What are the most important themes for the trading to focus on? Respond in less than 1000 characters."
    focus = agent.ask(question)
    return focus