import psycopg2
from psycopg2 import sql
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import asyncio

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("PSQL_HOST", "localhost"),
    "port": os.getenv("PSQL_PORT", "5432"),
    "database": os.getenv("PSQL_DATABASE", "news_db"),
    "user": os.getenv("PSQL_USER", "news"),
    "password": os.getenv("PSQL_PASSWORD", "news123"),
}


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def init_db():
    """初始化数据库，创建 news 表（如果不存在）"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS news (
                    id SERIAL PRIMARY KEY,
                    url VARCHAR(2048) UNIQUE NOT NULL,
                    title VARCHAR(1024) NOT NULL,
                    published TIMESTAMP,
                    summary TEXT,
                    content TEXT,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # 创建索引加速查询
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_news_url ON news(url);
                CREATE INDEX IF NOT EXISTS idx_news_fetched_at ON news(fetched_at DESC);
            """)
        conn.commit()
        print("数据库初始化完成")
    finally:
        conn.close()


def update_summary(url: str, summary: str):
    """更新新闻的摘要"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE news SET summary = %s WHERE url = %s
            """, (summary, url))
        conn.commit()
        print(f"摘要已保存: {url}")
    except Exception as e:
        print(f"更新摘要失败: {e}")
        conn.rollback()
    finally:
        conn.close()


async def _generate_summary_task(url: str, content: str):
    """后台任务：生成摘要并更新数据库"""
    try:
        from news.summarize import summarize_async
        summary = await summarize_async(content)
        update_summary(url, summary)
    except Exception as e:
        print(f"生成摘要失败 {url}: {e}")


async def save_news(url: str, title: str, published: Optional[datetime], content: str):
    """保存新闻，如果 URL 已存在则忽略（实现去重），并异步生成摘要

    Returns:
        tuple: (success: bool, summary_task: asyncio.Task | None)
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO news (url, title, published, content)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (url) DO NOTHING
            """, (url, title, published, content))
        conn.commit()

        # 创建后台任务生成摘要，返回任务对象以便等待
        summary_task = asyncio.create_task(_generate_summary_task(url, content))

        return True, summary_task
    except Exception as e:
        print(f"保存新闻失败: {e}")
        conn.rollback()
        return False, None
    finally:
        conn.close()


def news_exists(url: str) -> bool:
    """检查新闻是否已存在"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM news WHERE url = %s", (url,))
            return cur.fetchone() is not None
    finally:
        conn.close()


def get_news_by_time_range(
    start_time: datetime,
    end_time: datetime,
    limit: int = 100,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """获取指定时间范围内的新闻数据

    Args:
        start_time: 开始时间（精确到秒）
        end_time: 结束时间（精确到秒）
        limit: 返回记录数量限制，默认 100
        offset: 偏移量，用于分页，默认 0

    Returns:
        新闻字典列表，包含 id, url, title, published, summary, content, fetched_at
    """
    # 确保时间精确到秒（去掉微秒）
    start_time = start_time.replace(microsecond=0)
    end_time = end_time.replace(microsecond=0)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, url, title, published, summary, content, fetched_at
                FROM news
                WHERE published IS NOT NULL
                  AND published BETWEEN %s AND %s
                ORDER BY published DESC
                LIMIT %s OFFSET %s
            """, (start_time, end_time, limit, offset))
            rows = cur.fetchall()
            return [
                {
                    "id": row[0],
                    "url": row[1],
                    "title": row[2],
                    "published": row[3],
                    "summary": row[4],
                    "content": row[5],
                    "fetched_at": row[6],
                }
                for row in rows
            ]
    finally:
        conn.close()


def get_news_by_id(news_id: int) -> Optional[Dict[str, Any]]:
    """根据 ID 获取单条新闻

    Args:
        news_id: 新闻的数据库 ID

    Returns:
        新闻字典，如果不存在则返回 None
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, url, title, published, summary, content, fetched_at
                FROM news
                WHERE id = %s
            """, (news_id,))
            row = cur.fetchone()
            if row is None:
                return None
            return {
                "id": row[0],
                "url": row[1],
                "title": row[2],
                "published": row[3],
                "summary": row[4],
                "content": row[5],
                "fetched_at": row[6],
            }
    finally:
        conn.close()


def count_news_by_time_range(start_time: datetime, end_time: datetime) -> int:
    """统计指定时间范围内的新闻数量（精确到秒）"""
    # 确保时间精确到秒（去掉微秒）
    start_time = start_time.replace(microsecond=0)
    end_time = end_time.replace(microsecond=0)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*) FROM news
                WHERE published IS NOT NULL
                  AND published BETWEEN %s AND %s
            """, (start_time, end_time))
            return cur.fetchone()[0]
    finally:
        conn.close()
        


