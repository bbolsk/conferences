import finnhub
from dotenv import load_dotenv()
import os

load_dotenv()
API_KEY = os.environ.get('FINNHUB_KEY')
# Setup client
finnhub_client = finnhub.Client(api_key=API_KEY)