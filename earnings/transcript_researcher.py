from services.chatgpt import EarningsQA
import re
import nltk
import pandas as pd
import matplotlib.pyplot as plt
import os
from nltk.sentiment.vader import SentimentIntensityAnalyzer
nltk.download('vader_lexicon')# Compute sentiment labels




def load_transcripts(transcript_files=[]):
    transcript = ""
    if len(transcript_files) == 0:
        transcript_files = [
            'earnings_0.txt',
            'earnings_1.txt', 
            'earnings_2.txt', 
            'earnings_3.txt', 
        ]
    
    for file in transcript_files:
        try:
            with open(file, 'r') as f:
                transcript += f.read().strip() + "\n"
        except FileNotFoundError:
            print(f"Warning: Could not find {file}")

    return transcript

def ask_transcript(question:str):
    transcript = load_transcripts()
    qa = EarningsQA(transcript)
    answer = qa.chat_transcript(question)
    return answer

def get_followup_question(chat_answer:str):
    qa = EarningsQA('')
    question_followup = qa.chat_followup_question(chat_answer)
    return question_followup

def get_sentiment_df(transcript=[]):
    sa_scores = SentimentIntensityAnalyzer().polarity_scores
    transcript = load_transcripts(transcript)

    sentences = re.split(r'(?<!\d)\.(?!\d)', transcript)
    sentences = [s.strip() for s in sentences if s.strip()]
    alpha_percent = lambda text: 0 if not text else round(sum(1 for c in text if c.isalpha()) / len(text) * 100,1)
    sentiments = [{'scores': sa_scores(s), 'alpha_pct' : alpha_percent(s.replace(' ', '')), 'text' : s} for s in sentences]
    df = pd.DataFrame([{**d['scores'], 'alpha_pct': d['alpha_pct'], 'text': d['text']} for d in sentiments])
    # Calculate percentage of positive vs negative compound values

    return df

def calculate_sentiment(df:pd.DataFrame):
    total_sentences = len(df)
    if total_sentences == 0:
        return 0
        
    positive_count = len(df[df['compound'] > 0])
    negative_count = len(df[df['compound'] < 0]) 
    neutral_count = len(df[df['compound'] == 0])
    
    sentiment_ratios = {
        'positive_pct': round((positive_count / total_sentences) * 100, 1),
        'negative_pct': round((negative_count / total_sentences) * 100, 1),
        'neutral_pct': round((neutral_count / total_sentences) * 100, 1)
    }
    return sentiment_ratios

def plot_sentiment_histogram(df, alpha_threshold=None, bins=50):
    """
    Plot histogram of compound sentiment scores, optionally filtering by alpha percentage threshold
    
    Args:
        df: DataFrame containing 'compound' and 'alpha_pct' columns
        alpha_threshold: Optional minimum alpha percentage to include (default None)
        bins: Number of histogram bins (default 50)
    """    
    plot_df = df.copy()
    if alpha_threshold is not None:
        plot_df = plot_df[plot_df['alpha_pct'] > alpha_threshold]
        title = f'Sentiment Distribution (alpha % > {alpha_threshold})'
    else:
        title = 'Sentiment Distribution'

    plt.figure(figsize=(10, 6))
    plt.hist(plot_df['compound'], bins=bins, edgecolor='black')
    plt.title(title)
    plt.xlabel('Compound Sentiment Score')
    plt.ylabel('Frequency')
    plt.grid(True, alpha=0.3)
    plt.show()
    return
    
def get_positive_sentiment_ratio(df, nonalpha_threshold=20):
    """
    Calculate percentage of positive compound sentiment scores for sentences with nonalpha ratio above threshold
    
    Args:
        df: DataFrame containing 'compound' and 'nonalpha' columns
        nonalpha_threshold: Minimum nonalpha percentage to include in calculation (default 20)
    
    Returns:
        float: Percentage of positive compound scores (0-100)
    """
    filtered_df = df[df['alpha_pct'] > nonalpha_threshold]
    if len(filtered_df) == 0:
        return 0
        
    positive_count = len(filtered_df[filtered_df['compound'] > 0])
    return round((positive_count / len(filtered_df)) * 100, 1)


def analyze_transcript_sentiments(transcripts=[]):
    """
    Analyze sentiment for a list of transcripts
    
    Args:
        transcripts: List of transcript text strings
    
    Returns:
        list: List of sentiment ratio dictionaries for each transcript
    """
    sentiment_results = []
    if len(transcripts) == 0:
        transcripts = [f for f in os.listdir() if f.startswith('earnings_') and f.endswith('.txt')]

    for transcript in transcripts:
        df = get_sentiment_df([transcript])
        sentiment = calculate_sentiment(df)
        sentiment_results.append({'transcript' : transcript,'sentiment': sentiment})
        
    return sentiment_results


def main():
    # Read all earnings transcript files and concatenate
    
    transcript = load_transcripts()
    # Initialize EarningsQA with the transcript
    qa = EarningsQA(transcript)

    print("Welcome to the Earnings Call Q&A System")
    print("Type 'quit' to exit")
    print("-" * 50)

    while True:
        # Get question from user
        question = input("\nEnter your question: ").strip()
        
        # Check if user wants to quit
        if question.lower() == 'quit':
            print("\nThank you for using the Q&A system. Goodbye!")
            break
            
        # Get and print answer
        answer = qa.chat(question)
        print("\nAnswer:", answer)
        print("-" * 50)

if __name__ == "__main__":
    main()
