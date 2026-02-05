import os
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from news.db import get_news_by_time_range, get_news_by_id, init_db
from news.get_news import get_save_news
from news.generate_news import select_news, generate_morning_brief
from news.send import send_post
from datetime import datetime, timedelta
import asyncio
from apscheduler.schedulers.blocking import BlockingScheduler

load_dotenv()


def job():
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
    chat_id = os.getenv("GROUP_CHAT_ID")
    post = "# 今日要闻：\n\n" + generate_morning_brief(selected_ids)
    send_post(post, chat_id)


def main():
    scheduler = BlockingScheduler()
    scheduler.add_job(job, 'cron', hour=8, minute=0)
    print("服务启动，等待每天早上 8 点执行...")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    job()
    main()
