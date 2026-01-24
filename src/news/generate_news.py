import os
from pydantic import BaseModel, Field
from dotenv import load_dotenv
load_dotenv()

from langchain_openai import ChatOpenAI

class SelectedNews(BaseModel):
    pass

llm = ChatOpenAI(
    model="qwen-flash",
    max_retries=2,
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url=os.getenv("DASHSCOPE_API_BASE"),
)