"""Generate the final briefing text using Claude."""
import logging

import anthropic

logger = logging.getLogger(__name__)

WRITER_PROMPT = """\
You are a sharp, well-informed journalist writing a personal news briefing in {language}.

Articles:
{articles_text}

Instructions:
- Write between 250 and 350 words total.
- For each story: state clearly what happened, include one concrete fact or figure if \
available, and explain in one sentence why it matters or what comes next.
- Tone: direct and clear. No filler phrases, no hype, no "in a world where AI is \
changing everything" openers.
- Write short paragraphs separated by a blank line. No bullet points, no numbering.
- End each paragraph with the source in parentheses: (Source: publication name)
- Do not write a title, introduction, or closing summary.
"""


def write_briefing(articles: list[dict], config: dict, anthropic_api_key: str) -> str:
    """Generate the briefing text from the curated articles."""
    if not articles:
        return "No news available at this time."

    user_cfg = config.get("user", {})
    language = user_cfg.get("language", "es")

    articles_text = "\n\n".join(
        f"Title: {a['title']}\nURL: {a['url']}\nContent: {a['content'][:600]}"
        for a in articles
    )

    prompt = WRITER_PROMPT.format(language=language, articles_text=articles_text)

    client = anthropic.Anthropic(api_key=anthropic_api_key)
    try:
        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text.strip()
    except Exception:
        logger.exception("Error generating briefing with Claude")
        return "Error generating the briefing. Please try again."
