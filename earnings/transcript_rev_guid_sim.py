from services.chatgpt import EarningsQA
import os
from collections import deque
import json

def get_paragraphs_from_file(filename: str) -> list:
    """
    Read a file and split it into paragraphs, removing empty ones.
    
    Args:
        filename: Name of file to read
        
    Returns:
        List of non-empty paragraphs
    """
    with open(filename, 'r') as f:
        text = f.read()
        
    # Split on double newlines to separate paragraphs
    paragraphs = text.split(' ')
    
    # Remove empty paragraphs and those with just newlines
    cleaned = [p.strip() for p in paragraphs]
    cleaned = [p for p in cleaned if p and not p.isspace()]
    
    return cleaned

def get_all_earnings_paragraphs() -> dict:
    """
    Process all earnings_*.txt files in current directory.
    
    Returns:
        Dict mapping filenames to their paragraphs
    """
    results = {}
    
    # Get all earnings_*.txt files in current directory
    files = [f for f in os.listdir('.') if f.startswith('earnings_') and f.endswith('.txt')]
    
    for filename in files:
        results[filename] = get_paragraphs_from_file(filename)
        
    return results

def get_rev_guide_from_transcript():
    ea = EarningsQA()
    transcripts = get_all_earnings_paragraphs()
    for filename, words in transcripts.items():
        print(filename)
        if filename != 'earnings_0.txt':
            continue
        transcript_text = []
        character_count = 0

        chunk_size = 50                 # speed
        pad_size = 5                # inference, corr. money
        for ix in range(0, len(words), chunk_size):
            #if ix != 4150:
            #    continue
            pad = pad_size if (ix > pad_size) and (ix < len(words) - chunk_size - pad_size) else 0
            text = " ".join(words[ix - pad:ix+chunk_size + pad])
            character_count += len(text)
            print(ix)
            print(text)
            response = ea.get_revenue_guidance_parsers(text)
            rev_guide = response.choices[0].message.content
            rev_guide = json.loads(rev_guide)

            if rev_guide['revenue_guidance']is None:
                print("No guidance")
                print("="*30)
            else:
                return rev_guide['revenue_guidance']

    

if __name__ == "__main__":
    get_rev_guide_from_transcript()