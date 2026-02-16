import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime as dtdt
import os
def get_html(url: str) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()  # Raise an exception for bad status codes
        return response.text
    except requests.RequestException as e:
        print(f"Error fetching URL {url}: {e}")
        return ""


def extract_transcript_text(html_content: str) -> str:
    if not html_content:
        return ""
        
    # Parse HTML
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Get all text content
    text_content = soup.get_text()
    # Find the boundaries
    try:
        # Find the article body div
        article_body = soup.find('div', class_='article-body')
        if not article_body:
            return ""
            
        # Get all text from article body
        transcript = article_body.get_text().strip()
        
        # Clean up extra whitespace
        transcript = re.sub(r'\s+', ' ', transcript)
        
        return transcript
    except ValueError:
        print("Could not find transcript boundaries")
        return ""


def search_google_for_fool_transcripts(search_query: str) -> list[str]:
    """
    Search Google for fool.com URLs matching the search query.
    Returns list of fool.com URLs from first page of results.
    """
    # Construct Google search URL
    search_url = f"https://www.google.com/search?q=site:fool.com+{search_query.replace(' ', '+')}"
    # Get HTML content
    html_content = get_html(search_url)
    if not html_content:
        return []
        
    # Parse HTML
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Find all search result links
    fool_urls = []
    for link in soup.find_all('a'):
        href = link.get('href')
        if href and 'fool.com' in href:
            # Extract actual URL from Google redirect URL
            match = re.search(r'https://www\.fool\.com/earnings/call-transcripts[^&]*', href)
            if match:
                fool_url = match.group(0)
                fool_urls.append(fool_url)
                
    return fool_urls


def sort_links_by_date(links:list):
    """
    Sorts a list of Fool.com earnings call transcript links by date, newest to oldest.

    Args:
        links (list of str): List of URLs containing YEAR/MONTH/DATE format.

    Returns:
        list of str: URLs sorted by date (newest to oldest).
    """
    def extract_date(link:str):
        # Split the URL and look for the YYYY/MM/DD pattern
        parts = link.split('/')
        try:
            year, month, day = int(parts[5]), int(parts[6]), int(parts[7])
            return dtdt(year, month, day)
        except (IndexError, ValueError):
            return None  # Return None if date is not found or invalid

    # Create a list of tuples (date, link), filtering out invalid dates
    dated_links = [(extract_date(link), link) for link in links]
    dated_links = [item for item in dated_links if item[0] is not None]

    # Check if any transcripts are from the last 100 days
    if not dated_links:
        return []
        
    today = dtdt.now()
    days_threshold = 100
    recent_transcript = False
    
    for date, _ in dated_links:
        days_diff = (today - date).days
        if days_diff <= days_threshold:
            recent_transcript = True
            break
            
    if not recent_transcript:
        print("no transcripts in the last 100 days")
        return []
    
    # Sort by date in descending order
    sorted_links = sorted(dated_links, key=lambda x: x[0], reverse=True)

    # Return only the links
    return [link for _, link in sorted_links]


def download_transcripts(links:list):
    # Delete any existing earnings transcript files
    for file in os.listdir():
        if file.startswith('earnings_') and file.endswith('.txt'):
            os.remove(file)

    for i, link in enumerate(links):
        html_content = get_html(link)
        transcript_text = extract_transcript_text(html_content)
        filename = f'earnings_{i}.txt'
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(transcript_text)


def get_transcript(symbol:str):
    links = search_google_for_fool_transcripts(f"{symbol} earnings call transcript")
    download_transcripts(links)
    return links

if __name__ == "__main__":
    get_transcript('AVGO')