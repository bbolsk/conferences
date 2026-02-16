from dateutil import parser
import logging
logger = logging.getLogger(__name__)
from datetime import datetime, date
#from langchain.text_splitter import RecursiveCharacterTextSplitter

import requests
from bs4 import BeautifulSoup



def _convert_quarter(date_str:str) -> str:
    
    if type(date_str) is str:
        try:
            parsed_date = parser.parse(date_str, fuzzy=True)
        except:
            logger.warning(f"tools._convert_quarter cannot convert date: {date_str}")
            return
        
    elif isinstance(date_str, (datetime, date)):
        parsed_date = date_str
    quarter = (parsed_date.month - 1) // 3 + 1
    formatted_year = str(parsed_date.year)[-2:]
    quarter = f'Q{quarter}-{formatted_year}'
    return quarter

        

def _check_is_quarter(date_str:str) -> bool:

    if type(date_str) is str and date_str[0] == 'Q' and int(date_str[1])>0 and int(date_str[1]) <5 and date_str[2] == '-' and len(date_str) == 5:
        return True
    else:
        return False 


def get_quarter(date_str: str, N: int=0) -> str:
    if not date_str:
        return None
    if not _check_is_quarter(date_str):
        quarter = _convert_quarter(date_str)
    else:
        quarter = date_str
    if not quarter:
        return None
    q, y = int(quarter[1]), 2000 + int(quarter[-2:])
    target_year, target_quarter = divmod(q - 1 + N, 4)
    y += target_year
    q = target_quarter + 1
    return f"Q{q}-{str(y)[-2:]}"




def get_market_prefix():
    prefix = 'regular'
    current_time = dt.now()
    market_times = [current_time.replace(hour=4, minute=0, second=0), current_time.replace(hour=9, minute=30, second=0, microsecond=0), current_time.replace(hour=16, minute=0, second=0, microsecond=0)]
    if current_time > market_times[0] and current_time < market_times[1]:
            prefix = "pre"
    elif current_time > market_times[2]:
            prefix = "post"
    return prefix



def get_keywords(sentences, keyword_groups):
    sentences_lower = [sentence.lower() for sentence in sentences]
    keyword_groups_lower = [[keyword.lower() for keyword in group] for group in keyword_groups]
    matching_sentences = []
    for sentence in sentences_lower:
        for keywords in keyword_groups_lower:
            if all(keyword in sentence for keyword in keywords):
                matching_sentences.append(sentence)
                break
    if len(matching_sentences) == 0:
        return
    return [sentence for sentence in sentences if sentence.lower() in matching_sentences]


def get_chunks_earnings_metrics(text:str, keywords:list)->list:
    chunks = text.split("\n\n")     
    chunks = [chunk.strip() for chunk in chunks if chunk.strip()]
    chunks_earnings_metrics = get_keywords(chunks, keywords)
    return chunks_earnings_metrics


######
###### VISION 

def encode_image(path:str):
    import base64
    with open(path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')