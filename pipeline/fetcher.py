"""News fetching: Tavily web search + RSS via feedparser."""
import logging

import feedparser
from tavily import TavilyClient

logger = logging.getLogger(__name__)

# More specific query templates per topic to get higher-quality results
_QUERY_TEMPLATES = [
    "{topic} latest developments",
    "{topic} analysis impact",
]


def _build_queries(topic: str) -> list[str]:
    """Generate multiple targeted queries for a single topic."""
    return [t.format(topic=topic) for t in _QUERY_TEMPLATES]


def fetch_tavily(
    topics: list[str],
    api_key: str,
    days_back: int = 1,
    max_results_per_query: int = 3,
) -> list[dict]:
    """Search recent news for each topic using Tavily.

    Runs multiple targeted queries per topic to improve result quality.
    days_back: only return articles published in the last N days.
    """
    client = TavilyClient(api_key=api_key)
    seen_urls: set[str] = set()
    articles = []

    for topic in topics:
        for query in _build_queries(topic):
            try:
                response = client.search(
                    query=query,
                    search_depth="basic",
                    topic="news",
                    days=days_back,
                    max_results=max_results_per_query,
                )
                for r in response.get("results", []):
                    url = r.get("url", "")
                    if url in seen_urls:
                        continue
                    seen_urls.add(url)
                    articles.append({
                        "title": r.get("title", ""),
                        "url": url,
                        "content": r.get("content", ""),
                        "source": "tavily",
                        "topic": topic,
                    })
            except Exception:
                logger.exception("Error searching Tavily — query: '%s'", query)

    return articles


def fetch_rss(feed_urls: list[str], max_per_feed: int = 5) -> list[dict]:
    """Parse RSS feeds and return recent articles."""
    articles = []

    for url in feed_urls:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:max_per_feed]:
                articles.append({
                    "title": entry.get("title", ""),
                    "url": entry.get("link", ""),
                    "content": entry.get("summary", ""),
                    "source": "rss",
                    "topic": feed.feed.get("title", url),
                })
        except Exception:
            logger.exception("Error reading RSS feed '%s'", url)

    return articles


def fetch_all(
    config: dict,
    tavily_api_key: str,
    days_back: int = 1,
    custom_query: str | None = None,
) -> list[dict]:
    """Fetch from all configured sources and return a combined list.

    days_back: time window to search — days since the last briefing.
    custom_query: if provided, search only for this query instead of config topics.
    """
    interests = config.get("interests", {})
    custom_sources = interests.get("custom_sources", [])

    articles = []

    if tavily_api_key:
        if custom_query:
            logger.info("Searching Tavily for custom query: '%s'", custom_query)
            articles += fetch_tavily([custom_query], tavily_api_key, days_back=days_back)
        else:
            topics = interests.get("topics", [])
            if topics:
                logger.info("Searching Tavily for %d topics (last %d day(s))...", len(topics), days_back)
                articles += fetch_tavily(topics, tavily_api_key, days_back=days_back)

    if custom_sources:
        logger.info("Reading %d RSS feeds...", len(custom_sources))
        articles += fetch_rss(custom_sources)

    logger.info("Total articles fetched: %d", len(articles))
    return articles
