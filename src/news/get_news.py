import toml
import asyncio
import httpx
import feedparser
from trafilatura import fetch_url, extract
from datetime import datetime

from news.db import init_db, save_news, news_exists, get_news_by_time_range
from datetime import timedelta


def parse_published_time(published_parsed) -> datetime | None:
    """将 feedparser 的 published_parsed (struct_time) 转换为 datetime"""
    if published_parsed is None:
        return None
    try:
        return datetime(*published_parsed[:6])
    except Exception:
        return None


def get_full_content(url):
    downloaded = fetch_url(url)
    text = extract(downloaded)
    return text


async def fetch_feed(client, url):
    try:
        response = await client.get(url, timeout=10.0)
        feed = feedparser.parse(response.text)
        return feed.entries
    except Exception as e:
        print(f"请求失败 {url}: {e}")
        return []


async def get_save_news():
    urls = toml.load("config.toml")["rss_urls"]
    
    # 初始化数据库
    init_db()

    async with httpx.AsyncClient() as client:
        tasks = [fetch_feed(client, url) for url in urls]
        results = await asyncio.gather(*tasks)

        # 合并所有新闻条目并按链接去重
        all_news_dict = {}
        for sublist in results:
            for item in sublist:
                if item.link not in all_news_dict:
                    all_news_dict[item.link] = item

        all_news = list(all_news_dict.values())
        print(f"共搜集到 {len(all_news)} 条新闻（去重后）")

        saved_count = 0
        summary_tasks = []
        for news in all_news:
            # 数据库层面再次去重
            if news_exists(news.link):
                print(f"已存在，跳过: {news.title}")
                continue

            print(f"获取: {news.title}")
            full_content = get_full_content(news.link)

            success, summary_task = await save_news(
                url=news.link,
                title=news.title,
                published=parse_published_time(getattr(news, "published_parsed", None)),
                content=full_content,
            )
            if success:
                saved_count += 1
                print(f"  已保存（摘要生成中...）")
                if summary_task:
                    summary_tasks.append(summary_task)

        # 等待所有摘要生成完成
        if summary_tasks:
            print(f"\n等待 {len(summary_tasks)} 个摘要生成任务完成...")
            await asyncio.gather(*summary_tasks, return_exceptions=True)

        print(f"\n成功保存 {saved_count} 条新闻到数据库")

if __name__ == "__main__":
    asyncio.run(get_save_news())
    res = get_news_by_time_range(
        datetime.now() - timedelta(days=1),
        datetime.now(),
    )
    for news in res:
        output = f"{news['id']} 摘要: {news['summary']}"
        print(output)