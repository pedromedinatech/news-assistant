"""Curate and filter articles using Claude."""
import json
import logging

import anthropic

logger = logging.getLogger(__name__)

CURATOR_PROMPT = """\
You are a rigorous news editor. Select the {max_stories} best articles from the list \
below for a reader with the following profile:

- Topics of interest: {topics}
- Language: {language}

Article list (JSON):
{articles_json}

Selection criteria — in order of priority:
1. Concrete facts, data, or events. Reject vague trend pieces and opinion fluff.
2. Real-world impact: policy changes, product launches, research findings, market moves.
3. Credible sources. Deprioritize content farms, PR disguised as news, and speculation.
4. No duplicates. If two articles cover the same story, keep only the most informative one.
5. Prefer primary sources (official reports, direct announcements) over aggregators.

Reject any article that:
- Is mostly speculation or hype with no concrete news hook.
- Is a listicle, roundup, or "top X" piece with no original reporting.
- Covers a story already represented by a better article in the list.

Return ONLY a JSON array of the selected articles. No explanation, no extra text.
Each item must have: title, url, content, topic.
If fewer than {max_stories} articles meet the quality bar, return only those that do.
"""


def curate(articles: list[dict], config: dict, anthropic_api_key: str, custom_query: str | None = None) -> list[dict]:
    """Use Claude to select the most relevant articles."""
    if not articles:
        return []

    interests = config.get("interests", {})
    briefing_cfg = config.get("briefing", {})
    user_cfg = config.get("user", {})

    max_stories = briefing_cfg.get("max_stories", 5)
    topics = custom_query if custom_query else ", ".join(interests.get("topics", []))
    language = user_cfg.get("language", "es")

    # Trim content to avoid huge prompts
    trimmed = [
        {
            "title": a["title"],
            "url": a["url"],
            "content": a["content"][:500],
            "topic": a["topic"],
        }
        for a in articles
    ]

    prompt = CURATOR_PROMPT.format(
        max_stories=max_stories,
        topics=topics,
        language=language,
        articles_json=json.dumps(trimmed, ensure_ascii=False, indent=2),
    )

    client = anthropic.Anthropic(api_key=anthropic_api_key)
    try:
        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        selected = json.loads(raw)
        logger.info("Claude selected %d articles", len(selected))
        return selected
    except Exception:
        logger.exception("Error during curation with Claude")
        return articles[:max_stories]
