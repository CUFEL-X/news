import asyncio
import httpx
import feedparser
from trafilatura import fetch_url, extract

from news.db import init_db, save_news, news_exists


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


async def main(urls):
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
        for news in all_news:
            # 数据库层面再次去重
            if news_exists(news.link):
                print(f"已存在，跳过: {news.title}")
                continue

            print(f"获取: {news.title}")
            full_content = get_full_content(news.link)

            if save_news(
                url=news.link,
                title=news.title,
                published=getattr(news, "published", None),
                content=full_content,
            ):
                saved_count += 1
                print(f"  已保存")

        print(f"\n成功保存 {saved_count} 条新闻到数据库")


urls = [
    "https://www.cbsnews.com/latest/rss/main",
    "https://www.cbsnews.com/latest/rss/us",
    "https://www.cbsnews.com/latest/rss/politics",
    "https://www.cbsnews.com/latest/rss/world",
    "https://www.cbsnews.com/latest/rss/technology",
    "https://www.cbsnews.com/latest/rss/moneywatch",
    "https://www.cbsnews.com/latest/rss/space",
]
asyncio.run(main(urls))
