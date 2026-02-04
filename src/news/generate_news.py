import os
from pydantic import BaseModel, Field
from dotenv import load_dotenv
load_dotenv()

from langchain_openai import ChatOpenAI
from langchain.agents import create_agent

from news.db import get_news_by_time_range, get_news_by_id, init_db

class SelectedNews(BaseModel):
    ids: list[int] = Field(..., description="新闻ID列表")

llm = ChatOpenAI(
    model="qwen-plus",
    max_retries=2,
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url=os.getenv("DASHSCOPE_API_BASE"),
)

system_prompt = """
你是一位投资早报的编辑。用户会给你发送一批新闻的摘要，格式大概是这样的：

<id> 摘要: <摘要内容>

请你从中摘取对于投资者来说最重要的10条新闻,并以新闻ID列表的形式返回
"""

agent = create_agent(
    llm,
    response_format=SelectedNews,
)

writer = create_agent(
    llm,
)

def select_news(summaries: str) -> list[int]:
    response = agent.invoke({
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": summaries
            }
        ]
    })
    return response["structured_response"].ids


def generate_morning_brief(news_ids: list[int]) -> str:
    """根据新闻ID列表生成早报（MD超链接格式）

    Args:
        news_ids: 新闻ID列表

    Returns:
        早报字符串，格式为 [title](url)
    """
    lines = []
    for news_id in news_ids:
        news = get_news_by_id(news_id)
        if news:
            title = news["title"]
            url = news["url"]
            summary = news["summary"]
            lines.append(f"## [{title}]({url}) \n {summary} \n")
    return "\n".join(lines)

def main():
    from news.get_news import get_save_news
    from datetime import datetime, timedelta
    import asyncio
    init_db()
    asyncio.run(get_save_news())
    res = get_news_by_time_range(
        datetime.now() - timedelta(days=1),
        datetime.now(),
    )
    summaries = ""
    for news in res:
        summaries += f"{news['id']} 摘要: {news['summary']}\n"
    selected_ids = select_news(summaries)
    # print(summaries)
    print("选出的重要新闻ID:", selected_ids)
    morning_brief = generate_morning_brief(selected_ids)
    print("\n生成的早报内容:\n")
    print(morning_brief)


if __name__ == "__main__":
    main()