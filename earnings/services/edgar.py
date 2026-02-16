from bs4 import BeautifulSoup
import requests
from datetime import datetime as dt
from datetime import timedelta as dttd
import logging
logger = logging.getLogger(__name__)
from services import tools as tlz

class EdgarClient:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Skine Insights nick@skine.io',
        }

        return

    def _get_press_release_filename(self, link:str):
        #given link to the 8k, find the filename for the attachment

        def _parse_press_release_filename(html_response:str) -> str:
            soup = BeautifulSoup(html_response, 'html.parser')

            table = soup.find('table', {'summary': 'Document Format Files'})
            if table is None:
                return None

            filename = None
            for row in table.find_all('tr'):

                cells = row.find_all('td')

                if len(cells) > 3 and '99' in cells[3].get_text(strip=True): #sometimes there is a 99.2 with extra tables
                    link = cells[2].find('a')
                    if link:
                        filename = link.get('href').split('/')[-1]
                        break

            return filename

        response = requests.get(link, headers=self.headers)
        filename = _parse_press_release_filename(response.content)

        return filename

    def _get_eightks_from_listen(self, entries:BeautifulSoup, cik:str, historical:bool=False, overwrite:bool=False) -> list:
        eightks = []
        today = dt.now().date()
        
        for entry in entries:

            link = entry.find('link')['href']

            info = link.split("/")
            acc_num = info[7]

            summary=entry.find('summary').get_text()
            filing_type = entry.find('filing-type').get_text()
            filing_date_str = entry.find('updated').get_text()
            filing_datetime = dt.fromisoformat(filing_date_str)

            reporting_date= filing_datetime.date()

            is_date = (historical and reporting_date > (dt.now().date()- dt.timedelta(365))) or reporting_date == today
            is_filing_type = filing_type.lower() == '6-k' or (filing_type.lower() == '8-k' and 'Item 9.01' in summary)

            if (is_filing_type) and overwrite and is_date:
                filename = self._get_press_release_filename(link)
                if filename:
                    eightks.append({
                        "company" : None,
                        "accession_number" : acc_num,
                        "link" : f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_num}/{filename}",
                        "reporting_date": reporting_date,
                        "filing_datetime": filing_datetime,
                        'filing_type' : filing_type

                    })
                    logger.info(f"eightk found: https://www.sec.gov/Archives/edgar/data/{cik}/{acc_num}/{filename}")

        return eightks




    def parse_eightk(self, eightk:dict) -> None:
        logging.debug(f"parsing {eightk['company'].symbol} {eightk['link']}")
        parsings = None
        try:
            parser = None #Parser(eightk['link'])
            # save scraper.title ?
            eightk['text'] = parser.text
            eightk['title'] = parser.title
            parsings = parser.parsings
        except:
            logger.critical(f"scraper errored {eightk['company'].symbol} {eightk['link']}")
            eightk['text'] = None
        

        return parsings

    def listen_eightk(self, cik:str, overwrite:bool=False, historical:bool=False):
        url = f"https://www.sec.gov/cgi-bin/browse-edgar?company=&CIK={cik}&owner=exclude&count=100&output=atom"
        response = requests.get(url, headers = self.headers)

        soup = BeautifulSoup(response.text, 'xml')
        entries = soup.find_all('entry')
        eightks = self._get_eightks_from_listen(entries, cik, overwrite=overwrite, historical=historical)
        if not historical and len(eightks) > 1:
            logger.info(f"multiple earnings eightks found! {[k['accession_number'] for k in eightks]}")
        added = []
        for eightk in eightks:
            parsings = self.parse_eightk(eightk)
            self.process_chunks(eightk['accession_number'], parsings)
            #self.process_bullet_points(eightk['accession_number'])
            added.append((eightk['accession_number'], eightk['reporting_date'], eightk['link']))

        return added

