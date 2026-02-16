from openai import OpenAI
from datetime import datetime, timedelta, date
import time
import os
import json
from pydantic import BaseModel, Field

from typing import Literal, Optional, List
#from django.db import connection

import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)
from dotenv import load_dotenv
load_dotenv()

class OpenAIBase():

    def __init__(self) -> None:
        self.TOKEN_RATE_LIMIT = 40000
        self.CHAT_WORKERS = 1
        self.client = OpenAI(api_key = os.environ.get("OPENAI_API_KEY"))
        self.tokens = [] # timestamp, prompt, response, total
        self.model_name = "gpt-4o-2024-11-20"
        self.finetune_model = None
        #nltk_dir = "./earnings/services/openai/nltk_data"
        #nltk.data.path.append(nltk_dir)
        self.tools, self.tool_choice = self._def_tools()
        self.response_format = None
        #self._get_chunks = tlz.get_chunks
        self._batch_data = []
        self.batch_file = []
        self.batch_job = []
        return

    def use_gpt4(self):
        self.model_name = 'gpt-4-1106-preview'
        return

    def use_gpt3(self):
        self.model_name = 'gpt-3.5-turbo-1106'
        return


    def ask(self, question:str):
        messages = [
            {"role": "user", "content": question}
        ]

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0
        )

        return response.choices[0].message.content

    ## TOKEN API MANAGEMENT
    def _get_tokens_per_minute(self):
        if len(self.tokens) == 0:
            return 0
        one_minute_ago = self.tokens[-1][0] - 60
        recent = (token for token in self.tokens if token[0] > one_minute_ago)
        return recent

    def _check_tokens(self, response) -> None:
        token = (response['created'], response['usage']['prompt_tokens'], response['usage']['completion_tokens'], response['usage']['total_tokens'])
        self.tokens.append(token)
        recent = self._get_tokens_per_minute()
        tpm = sum([r[3] for r in recent])
        with open(f"{self.BASE_DIR}tokens.csv", "a") as f:
            f.write(f"{token[0]},{token[1]},{token[2]},{token[3]},{tpm}\n")

        if tpm > self.TOKEN_RATE_LIMIT*.95:
            logger.info(f"Tokens: {self.tokens[-10:]}")
            logger.warning(f"Rate Getting Close! Waiting for 60 seconds.")
            time.sleep(60)    
        return

    def _save_response_tokens(self, response:dict, return_tokens:bool=False):
        try:
            logger.info(f"TOKENS: {response.usage.total_tokens}")
            if return_tokens:
                return response.usage.total_tokens
        except:
            logger.critical(f"_save_response_tokens cant save. {response}")
        return 

   ## HELPER FUNCTIONS
    def _get_chunk_embeddings(self, chunks:list) -> list:
        #given a list of chunks as string, return a list of embeddings for each chunk
        embeddings = []
        for chunk in chunks:
            response = self.client.embeddings.create(
                input=chunk,
                model="text-embedding-3-small"
            )

            tokens=self._save_response_tokens(response, return_tokens=True)
            embeddings.append((response.data[0].embedding, tokens))
        return embeddings
    
    def _cosine(self, v1, v2):
        sumxx, sumxy, sumyy = 0, 0, 0
        for i in range(len(v1)):
            x = v1[i]
            y = v2[i]
            sumxx += x*x
            sumyy += y*y
            sumxy += x*y
        return sumxy / ((sumxx**0.5) * (sumyy**0.5))

    def get_semantic_match(self, texts:list, prompt:str) -> list:

        text_embedds = self._get_chunk_embeddings(texts)

        prompt_embedd = self._get_chunk_embeddings([prompt])[0]

        text_relevance = [self._cosine(text[0], prompt_embedd[0]) for text in text_embedds]
        text_rel_index = sorted(range(len(text_relevance)), key=lambda i: text_relevance[i], reverse=True)

        texts_sorted = [(texts[i][0], text_relevance[i]) for i in text_rel_index]
        
        return texts_sorted
    



    ## TOOLING

    def _def_tools(self):
        return None, None

    def _process_tool_results(self, response):
        tool_calls = response.choices[0].message.tool_calls
        logger.debug(f"=========\n{tool_calls}")
        results = {'tools' : None, 'response': response}
        if not tool_calls or len(tool_calls) == 0:
            logger.debug(f"-- no tools needed")
            return results
        messages = []
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            tool_args = json.loads(tool_call.function.arguments)
            if len(tool_args) == 0:
                print("NO TOOLS NEEDED")
                return {'tools' : None, 'response': response}
            messages.append(
                {
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "args" : tool_args,
                    #"content": function_response,
                }
            )
            results['tools'] = messages

        return results  



    ## BATCH PROCESSING

    def check_batch_status(self, batch_id:str=''):
        if batch_id == '':
            batch_id = self.batch_job[-1]['id']
        batch_info = self.client.batches.retrieve(batch_id)
        
        return batch_info

    def _save_batch_file(self, fname:str):
        with open(f".{fname}.jsonl", 'wb') as f:
            for item in self._batch_data:
                json_str = json.dumps(item)
                f.write(json_str.encode('utf-8'))
                f.write(b'\n')
        self._batch_data = []
        logger.info(f"Batch file created and saved to .{fname}.jsonl")
        

    def _upload_batch_file(self, fname:str):
        batch_file = self.client.files.create(
            file=open(f"./email_search/services/{fname}.jsonl", "rb"),
            purpose="batch"
        )
        logger.info(f"Batch file uploaded to OpenAI: {batch_file}")
        self.batch_file.append({'id': batch_file.id, 'fname': fname, 'file': batch_file})

        
    def _prepare_batch_file(self, messages: List[dict], fname:str, model_name: str = "gpt-3.5-turbo-0125", url:str="/v1/chat/completions"):

        for ix, message in enumerate(messages, start=1):

            if "embedd" in url:
                batch_item = {
                    "custom_id": message['id'],
                    "method": "POST",
                    "url": url,
                    "body": {
                        "model": model_name,
                        "input" : message['content']
                    }
                }
            elif "chat" == url:
                batch_item = {
                    "custom_id": message['id'],
                    "method": "POST",
                    "url": url,
                    "body": {
                        "model": model_name,
                        "messages": message['content'],
                        "max_tokens": 1000
                    }
                } 
            self._batch_data.append(batch_item)


        self._save_batch_file(fname)
        self._upload_batch_file(fname)

    def _create_batch_job(self, fname:str, url=str):
        file_id = self.batch_file[-1]['id']
        fname = self.batch_file[-1]['fname']

        batch_info = self.client.batches.create(
            input_file_id=file_id,
            endpoint=url,
            completion_window="24h",
            metadata={
            "fname": fname,
            'file_id' : file_id
            }
        )
        logger.info(f"Batch job created: {batch_info}")
        self.batch_job.append({'id': batch_info.id, 'fname': fname, 'file': batch_info})
        return
    
    def _get_batch_list(self, limit:int=25):
        return self.client.batches.list(limit=limit)

    def _get_batch_job(self, batch_id:str=''):
        if batch_id == '':
           batch_id = self.batch_job[-1]['id']

        output_file_id = None
        while output_file_id is None:
            batch_status = self.check_batch_status(batch_id)
            output_file_id = batch_status.output_file_id
            time.sleep(2)
            logger.info("Waited for 2 seconds before retrieving batch job output")
        response = self.client.files.content(output_file_id)
        return response


    def _parse_jsonl(self, jsonl_string: str):

        parsed_data = []
        for line in jsonl_string.strip().split('\n'):
            try:
                parsed_data.append(json.loads(line))
            except json.JSONDecodeError as e:
                logger.error(f"Error parsing JSON line: {line}")
                logger.error(f"JSONDecodeError: {e}")
                continue
        return parsed_data



    

    def process_batch_company_daily_report(self, fname:str='comapny_daily_report'):
        url="/v1/embeddings"
        news = News.objects.filter(embedding__isnull=True).values('text', 'id')
        news_chunks = [{'id': f'news-{item["id"]}', 'content':  item['text']} for item in news]
        if len(news_chunks) == 0:
            logger.info(f"no news items to embedd")
            return
        logger.info(f"news items to embedd: {len(news_chunks)}")
        self._prepare_batch_file(messages=news_chunks, fname=fname, model_name='text-embedding-3-small', url=url)
        self._create_batch_job(fname, url=url )
        response = self._get_batch_job()
        embedds = self._parse_jsonl(response.text)

        self._batch_update_news_embeddings(embedds)

        return

    def _create_prompt_message(self, symbol: str, data_obj: list):

        context = {
            'Task': f"You are a fundamental stock research assistant provided with many emails of research reports for a given company: {symbol}. Use the provided emails to synthesize important information about the company.",
            'Task Rules': [
                "Break your response into the following sections: News.",
                "Do not omit any important information from the emails.",
                "Ensure information is placed in the correct section.",
                "Avoid redundancy by ensuring each piece of information is unique and not repeated."
            ],
            "Emails": data_obj,
            "Output Check": f"Remove anything that cannot be supported by the emails provided. Remove any redundant information in the report. Do not omit any imporant news about the company. Ensure points are concise and to the point in the context of {symbol}"
        }

        context_json = json.dumps(context)

        message = [{'role': 'system', 'content': context_json}]
        
        logger.debug(f"Prompt message: {message}")
        return message


    def get_completion_request(self, messages, tools=None, tool_choice=None, model=None, temperature=0):

        response = self.client.chat.completions.create(
            model=model or self.model_name,
            messages=messages,
            tools=tools,
            tool_choice=tool_choice,
            temperature=temperature
        )

        results = self._process_tool_results(response)
        return results
    


    def process_parse_request(self, content:str, finetune_model=None, temperature=0):
        message_user = {'role' : 'user', 'content' : content}
        response = self._get_parse_request([message_user], finetune_model=finetune_model, temperature=temperature)
        content = json.loads(response.choices[0].message.content)
        message_assistant = {'role' : 'assistant', 'content' : content['contents']}
        messages = {'user': message_user, 'assistant' : message_assistant}
        return messages
    
    def _get_parse_request(self, messages, finetune_model=None, temperature=0, ):

        response = self.client.beta.chat.completions.parse(
            model= finetune_model or self.finetune_model or 'gpt-4o-mini',
            messages=messages,
            response_format = self.response_format,
            temperature=temperature
        )

        return response

    def process_response(self, response):
        pass



class ContentParser(OpenAIBase):
    def __init__(self, temperature=0) -> None:
        super().__init__()
        self.model_name='gpt-4o'
        self.finetune_model = 'ft:gpt-4o-mini-2024-07-18:skine::A1i6LRr5'

        class RevenueGuidance(BaseModel):
            revenue_guidance: float
           

        self.response_format = RevenueGuidance

class EarningsQA(OpenAIBase):
    def __init__(self, transcript:str=None) -> None:
        super().__init__()
        self.transcript = transcript
        self.tools, self.tool_functions = self._def_tools()

        class RevenueGuidance(BaseModel):
            revenue_guidance: Optional[float]
           

        self.response_format = RevenueGuidance
    def _def_tools(self):
        tools = [
            {
                "type": "function",
                "function" : {
                    "name": "display_revenue_guidance",
                    "parameters" : {
                        "type": "object",
                        "properties" : {
                            "median_revenue": {"type": "string", "description" : "The median of the projected revenue guided by the company."}
                        }
                    }
                }
            }

        ]

        return tools, None
    
    def chat_transcript(self, question:str):
        messages = [
            {"role": "system", "content": "You are a helpful assistant analyzing an earnings call transcripts. Be specific. Be quantitative. Only reply based on what is in the transcript. Answer in one paragraph at most. Use bullet points if needbe."},
            {"role": "user", "content": f"Here are all earnings call transcripts:\n\n{self.transcript}\n\nQuestion: {question}"}
        ]

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0
        )

        return response.choices[0].message.content

    def chat_followup_question(self, chat_answer:str):
        messages = [
            {"role": "system", "content": "You are trying to understand more about a company based on a summary of their latest earnings call. The information you seek would be in the recent earnings call transcripts. Respond with ONLY the question as text. Nothing else."},
            {"role": "user", "content": f"{chat_answer}. what follow up question would you ask to understand the call more, based on this summary? "}
        ]

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0
        )

        return response.choices[0].message.content

    def find_revenue_guidance(self):
        question = "Given the exact text where the company talks about guidance for the following quarter, what would be the median revenue guidance?"
        
        with open('earnings_0.txt', 'r') as f:
            transcript += f.read().strip() + "\n"


        messages = [
            {"role": "system", "content": "You are a helpful assistant analyzing an earnings call transcripts. Only reply based on what is in the transcript."},
            {"role": "user", "content": f"Here are all earnings call transcripts:\n\n{transcript}\n\nQuestion: {question}"}
        ]

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0
        )

        return response.choices[0].message.content



    def get_revenue_guidance_tools(self, text:str):
        quarter = "third"
        question = f"Here is the text of a company transcript: {text}. What is the median company guidance or expectations for the {quarter} quarter in percent terms?"
        
        messages = [
            {"role": "user", "content": question}
        ]

        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0,
            tools=self.tools
        )

        print(response.choices[0].message.content)
        tool_results = self._process_tool_results(response)
        print(tool_results)
        return tool_results
    

    def get_revenue_guidance_parsers(self, text:str):
        quarter = "third"
        question = f"Here is the text of a company transcript: {text}. What is the median company guidance or expectations for the {quarter} quarter in percent terms?"
        
        messages = [
            {"role": "user", "content": question}
        ]
        response = self.client.beta.chat.completions.parse(
            model= self.model_name,
            messages=messages,
            response_format = self.response_format
        )

        return response